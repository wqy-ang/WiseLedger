from decimal import ROUND_DOWN, Decimal
from io import BytesIO
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from PIL import Image, ImageOps
from sqlalchemy import update

from ..models.ledger import SavingsGoal, User, UserAvatar
from ..schemas.profile import SavingsGoalResponse, SavingsGoalWrite, ThemePreference
from .auth import CurrentUserId, DbSession, lock_active_user, require_same_origin

router = APIRouter(prefix="/api/profile", tags=["个人中心"])

MAX_AVATAR_BYTES = 5 * 1024 * 1024
MAX_IMAGE_PIXELS = 4096 * 4096
AVATAR_SIZE = (256, 256)
AVATAR_HEADERS = {"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"}


@router.put("/theme", response_model=ThemePreference, dependencies=[Depends(require_same_origin)])
def save_theme(
    payload: ThemePreference, user_id: CurrentUserId, db: DbSession, response: Response,
) -> ThemePreference:
    result = db.execute(
        update(User).where(User.id == user_id, User.is_deleted.is_(False)).values(theme=payload.theme)
    )
    if result.rowcount == 0:
        raise HTTPException(status_code=401, detail="请先登录。")
    db.commit()
    response.headers["Cache-Control"] = "private, no-store"
    return payload


async def read_avatar_upload(request: Request) -> BytesIO:
    image = BytesIO()
    async for chunk in request.stream():
        if image.tell() + len(chunk) > MAX_AVATAR_BYTES:
            raise HTTPException(status_code=413, detail="头像文件最多 5 MB。")
        image.write(chunk)
    image.seek(0)
    return image


def normalize_avatar(source: BytesIO) -> bytes:
    try:
        with Image.open(source, formats=("JPEG", "PNG", "WEBP")) as image:
            if image.width * image.height > MAX_IMAGE_PIXELS:
                raise HTTPException(status_code=422, detail="头像图片尺寸过大，请缩小后再上传。")
            if getattr(image, "is_animated", False):
                raise HTTPException(status_code=422, detail="请选择静态图片作为头像。")
            oriented = ImageOps.exif_transpose(image)
            thumbnail = ImageOps.fit(oriented.convert("RGBA"), AVATAR_SIZE, Image.Resampling.LANCZOS)
            # Copy pixels only, discarding EXIF, text chunks, and other source metadata.
            clean = Image.new("RGBA", AVATAR_SIZE)
            clean.paste(thumbnail)
            output = BytesIO()
            clean.save(output, format="PNG")
            return output.getvalue()
    except Image.DecompressionBombError:
        raise HTTPException(status_code=422, detail="头像图片尺寸过大，请缩小后再上传。") from None
    except (OSError, ValueError, SyntaxError):
        raise HTTPException(status_code=422, detail="无法读取图片，请选择有效的 JPEG、PNG 或 WebP。") from None


@router.get("/avatar", response_class=Response, responses={204: {"description": "使用默认头像"}})
def get_avatar(user_id: CurrentUserId, db: DbSession) -> Response:
    avatar = db.get(UserAvatar, user_id)
    if avatar is None:
        return Response(status_code=204, headers=AVATAR_HEADERS)
    return Response(avatar.image, media_type="image/png", headers=AVATAR_HEADERS)


@router.put(
    "/avatar", response_class=Response, dependencies=[Depends(require_same_origin)],
    openapi_extra={"requestBody": {"required": True, "content": {
        content_type: {"schema": {"type": "string", "format": "binary"}}
        for content_type in ("image/jpeg", "image/png", "image/webp")
    }}},
)
def save_avatar(
    user_id: CurrentUserId, upload: Annotated[BytesIO, Depends(read_avatar_upload)], db: DbSession,
) -> Response:
    image = normalize_avatar(upload)
    lock_active_user(db, user_id)
    avatar = db.get(UserAvatar, user_id)
    if avatar is None:
        db.add(UserAvatar(user_id=user_id, image=image))
    else:
        avatar.image = image
    db.commit()
    return Response(image, media_type="image/png", headers=AVATAR_HEADERS)


@router.delete("/avatar", status_code=204, dependencies=[Depends(require_same_origin)])
def clear_avatar(user_id: CurrentUserId, db: DbSession) -> Response:
    lock_active_user(db, user_id)
    avatar = db.get(UserAvatar, user_id)
    if avatar is not None:
        db.delete(avatar)
        db.commit()
    return Response(status_code=204, headers=AVATAR_HEADERS)


def savings_goal_response(goal: SavingsGoal) -> SavingsGoalResponse:
    remaining = max(Decimal("0.00"), goal.target_amount - goal.saved_amount)
    percent = min(Decimal("100"), goal.saved_amount * 100 / goal.target_amount)
    return SavingsGoalResponse(
        target_amount=goal.target_amount,
        saved_amount=goal.saved_amount,
        deadline=goal.deadline,
        remaining_amount=remaining,
        progress_percent=percent.quantize(Decimal("0.01"), rounding=ROUND_DOWN),
    )


@router.get("/savings-goal", response_model=SavingsGoalResponse | None)
def get_savings_goal(user_id: CurrentUserId, db: DbSession, response: Response) -> SavingsGoalResponse | None:
    response.headers["Cache-Control"] = "private, no-store"
    goal = db.get(SavingsGoal, user_id)
    return savings_goal_response(goal) if goal is not None else None


@router.put("/savings-goal", response_model=SavingsGoalResponse, dependencies=[Depends(require_same_origin)])
def save_savings_goal(
    payload: SavingsGoalWrite, user_id: CurrentUserId, db: DbSession, response: Response,
) -> SavingsGoalResponse:
    lock_active_user(db, user_id)
    goal = db.get(SavingsGoal, user_id)
    if goal is None:
        goal = SavingsGoal(user_id=user_id)
        db.add(goal)
    goal.target_amount = payload.target_amount
    goal.saved_amount = payload.saved_amount
    goal.deadline = payload.deadline
    db.commit()
    response.headers["Cache-Control"] = "private, no-store"
    return savings_goal_response(goal)
