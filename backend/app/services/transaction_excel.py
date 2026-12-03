"""Read and write the WiseLedger bill workbook format."""

from collections.abc import Iterable
from datetime import date, datetime
from io import BytesIO
from re import fullmatch, split
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile, ZipFile
from zlib import error as ZipCompressionError

from defusedxml.common import DefusedXmlException
from openpyxl import Workbook, load_workbook
from openpyxl.cell import WriteOnlyCell
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.utils.exceptions import InvalidFileException
from pydantic import ValidationError

from ..models.ledger import Category, Transaction
from ..schemas.transaction import TransactionWrite

XLSX_MEDIA_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
MAX_UPLOAD_BYTES = 5 * 1024 * 1024
MAX_ROWS = 5000
MAX_UNCOMPRESSED_BYTES = 32 * 1024 * 1024
LEGACY_HEADERS = ("日期", "类型", "分类", "金额", "备注")
HEADERS = (*LEGACY_HEADERS, "标签")
SHEET_NAME = "收支明细"
KIND_LABELS = {"income": "收入", "expense": "支出"}
KINDS = {label: kind for kind, label in KIND_LABELS.items()}
FIELD_HINTS = {
    "occurred_on": "日期须为有效的 YYYY-MM-DD 日期",
    "amount": "金额须大于 0，整数部分最多 10 位，小数最多两位",
    "note": "备注最多 255 个字符",
    "tags": "最多填写 10 个标签，每个 20 字以内，用逗号分隔",
}


class ExcelFormatError(ValueError):
    pass


def text_cell(sheet, value: str):
    # Keep formula-looking user notes as literal text.
    value = ILLEGAL_CHARACTERS_RE.sub("\ufffd", value).replace("\ufffe", "\ufffd").replace("\uffff", "\ufffd")
    cell = WriteOnlyCell(sheet, value=value)
    cell.data_type = "s"
    return cell


def build_workbook(
    rows: Iterable[tuple[Transaction, str]], categories: Iterable[Category] = (),
) -> BytesIO:
    workbook = Workbook(write_only=True)
    sheet = workbook.create_sheet(SHEET_NAME)
    sheet.freeze_panes = "A2"
    for column, width in zip("ABCDEF", (15, 10, 18, 18, 40, 32), strict=True):
        sheet.column_dimensions[column].width = width
    sheet.append(HEADERS)
    last_row = 1
    for record, category_name in rows:
        amount = WriteOnlyCell(sheet, value=record.amount)
        amount.number_format = "0.00"
        sheet.append((
            record.occurred_on.isoformat(), KIND_LABELS[record.kind],
            text_cell(sheet, category_name), amount,
            text_cell(sheet, record.note) if record.note else None,
            text_cell(sheet, "，".join(record.tags)) if record.tags else None,
        ))
        last_row += 1
    sheet.auto_filter.ref = f"A1:F{last_row}"

    if categories:
        guide = workbook.create_sheet("填写说明")
        guide.column_dimensions["A"].width = 16
        guide.column_dimensions["B"].width = 72
        guide.append(("字段", "填写方法"))
        guide.append(("日期", "填写 Excel 日期，或使用 YYYY-MM-DD 格式的文本。"))
        guide.append(("金额", "填写正数，最多两位小数。用类型区分收入和支出。"))
        guide.append(("备注", "选填，最多 255 个字符。"))
        guide.append(("标签", "选填，用逗号分隔。最多 10 个，每个最多 20 个字符。"))
        guide.append(("类型", "可用分类"))
        for category in categories:
            guide.append((KIND_LABELS[category.kind], text_cell(guide, category.name)))

    output = BytesIO()
    workbook.save(output)
    output.seek(0)
    return output


def require_workbook_archive(source: BytesIO) -> None:
    with ZipFile(source) as archive:
        members = archive.infolist()
        if len(members) > 256 or sum(member.file_size for member in members) > MAX_UNCOMPRESSED_BYTES:
            raise ExcelFormatError("工作簿内容过大，请删除多余的工作表或拆分后上传。")
        if "[Content_Types].xml" not in archive.namelist() or any(
            member.filename.lower().endswith("vbaproject.bin") for member in members
        ):
            raise ExcelFormatError("请选择不含宏的 .xlsx 工作簿。")


def transaction_from_row(cells, category_ids: dict[tuple[str, str], int]) -> TransactionWrite:
    if any(cell.data_type in ("f", "e") for cell in cells):
        raise ExcelFormatError("请将公式或错误值替换为实际内容。")
    raw_date, raw_kind, raw_category, raw_amount, note, raw_tags = (cell.value for cell in cells)
    kind = KINDS.get(str(raw_kind).strip())
    if kind is None:
        raise ExcelFormatError("类型须填写「收入」或「支出」。")
    category_id = category_ids.get((kind, str(raw_category).strip()))
    if category_id is None:
        raise ExcelFormatError("分类须与该收支类型匹配，请参考模板中的可用分类。")

    if isinstance(raw_date, datetime):
        if raw_date.time() != datetime.min.time():
            raise ExcelFormatError(FIELD_HINTS["occurred_on"] + "。")
        raw_date = raw_date.date()
    date_text = raw_date.isoformat() if isinstance(raw_date, date) else str(raw_date).strip()
    if not fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", date_text):
        raise ExcelFormatError(FIELD_HINTS["occurred_on"] + "。")
    try:
        return TransactionWrite(
            kind=kind,
            category_id=category_id,
            amount=str(raw_amount).strip(),
            occurred_on=date_text,
            note=None if note is None else str(note),
            tags=[] if raw_tags is None else [
                tag.strip() for tag in split(r"[,，]", str(raw_tags)) if tag.strip()
            ],
        )
    except ValidationError as error:
        field = error.errors()[0]["loc"][0]
        raise ExcelFormatError(FIELD_HINTS.get(field, "请检查填写内容") + "。") from None


def read_workbook(source: BytesIO, categories: Iterable[Category]) -> list[TransactionWrite]:
    category_ids = {(category.kind, category.name): category.id for category in categories}
    records = []
    try:
        require_workbook_archive(source)
        source.seek(0)
        workbook = load_workbook(source, read_only=True, data_only=False, keep_links=False)
        try:
            if not workbook.worksheets:
                raise ExcelFormatError("工作簿没有可读取的工作表。")
            sheet = workbook[SHEET_NAME] if SHEET_NAME in workbook.sheetnames else workbook.worksheets[0]
            sheet.reset_dimensions()
            rows = sheet.iter_rows(max_col=len(HEADERS))
            header = next(rows, ())
            labels = tuple(str(cell.value).strip() if cell.value is not None else "" for cell in header)
            if labels not in (HEADERS, (*LEGACY_HEADERS, "")):
                raise ExcelFormatError("第 1 行表头须依次为「日期、类型、分类、金额、备注」，第 6 列可填写「标签」。")
            for row_number, cells in enumerate(rows, start=2):
                if row_number > MAX_ROWS + 1:
                    raise ExcelFormatError(f"每次最多导入 {MAX_ROWS} 行，请拆分后上传。")
                if all(cell.value in (None, "") for cell in cells):
                    continue
                if not labels[-1] and cells[-1].value not in (None, ""):
                    raise ExcelFormatError(f"第 {row_number} 行填写了标签，请补上第 6 列表头「标签」。")
                try:
                    records.append(transaction_from_row(cells, category_ids))
                except ExcelFormatError as error:
                    raise ExcelFormatError(f"第 {row_number} 行：{error}") from None
        finally:
            workbook.close()
    except ExcelFormatError:
        raise
    except (BadZipFile, ZipCompressionError, InvalidFileException, DefusedXmlException, ParseError,
            KeyError, IndexError, TypeError, ValueError, OSError, RuntimeError, OverflowError) as error:
        raise ExcelFormatError("无法读取工作簿，请用 Excel 另存为 .xlsx 后重试。") from error
    if not records:
        raise ExcelFormatError("工作簿没有可导入的账单，请从第 2 行开始填写。")
    return records
