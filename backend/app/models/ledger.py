"""ORM mappings for the existing MySQL tables defined in init.sql."""

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import JSON, Boolean, CheckConstraint, Computed, FetchedValue, ForeignKey
from sqlalchemy import ForeignKeyConstraint, Index, String, UniqueConstraint, or_, text
from sqlalchemy.dialects.mysql import BIGINT, DECIMAL, ENUM, MEDIUMBLOB, TIMESTAMP
from sqlalchemy.orm import Mapped, mapped_column

from ..database import Base


class User(Base):
    __tablename__ = "users"
    __table_args__ = (UniqueConstraint("username", name="uq_users_username"),)

    id: Mapped[int] = mapped_column(BIGINT(unsigned=True), primary_key=True)
    username: Mapped[str] = mapped_column(String(50))
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(ENUM("user", "admin"), server_default="user")
    theme: Mapped[str] = mapped_column(ENUM("teal", "blue", "violet", "amber"), server_default="teal")
    is_deleted: Mapped[bool] = mapped_column(Boolean, server_default=text("0"))
    created_at: Mapped[datetime] = mapped_column(TIMESTAMP, server_default=text("CURRENT_TIMESTAMP"))


class UserAvatar(Base):
    __tablename__ = "user_avatars"

    user_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True),
        ForeignKey("users.id", name="fk_user_avatars_user", ondelete="CASCADE"),
        primary_key=True,
        autoincrement=False,
    )
    image: Mapped[bytes] = mapped_column(MEDIUMBLOB)


class SavingsGoal(Base):
    __tablename__ = "savings_goals"
    __table_args__ = (
        CheckConstraint("target_amount > 0", name="chk_savings_goals_target"),
        CheckConstraint("saved_amount >= 0", name="chk_savings_goals_saved"),
    )

    user_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True),
        ForeignKey("users.id", name="fk_savings_goals_user", ondelete="CASCADE"),
        primary_key=True,
        autoincrement=False,
    )
    target_amount: Mapped[Decimal] = mapped_column(DECIMAL(12, 2))
    saved_amount: Mapped[Decimal] = mapped_column(DECIMAL(12, 2))
    deadline: Mapped[date]


class Category(Base):
    __tablename__ = "categories"
    __table_args__ = (
        UniqueConstraint("owner_key", "kind", "name", name="uq_categories_owner_kind_name"),
        UniqueConstraint("id", "kind", name="uq_categories_id_kind"),
        Index("ix_categories_user", "user_id"),
    )

    id: Mapped[int] = mapped_column(BIGINT(unsigned=True), primary_key=True)
    name: Mapped[str] = mapped_column(String(50))
    kind: Mapped[str] = mapped_column(ENUM("income", "expense"))
    user_id: Mapped[int | None] = mapped_column(
        BIGINT(unsigned=True), ForeignKey("users.id", name="fk_categories_user")
    )
    owner_key: Mapped[int] = mapped_column(
        BIGINT(unsigned=True), Computed("COALESCE(user_id, 0)", persisted=True)
    )

    @property
    def is_custom(self) -> bool:
        return self.user_id is not None

    @classmethod
    def visible_to(cls, user_id: int | None):
        shared = cls.user_id.is_(None)
        return shared if user_id is None else or_(shared, cls.user_id == user_id)


class Transaction(Base):
    __tablename__ = "transactions"
    __table_args__ = (
        ForeignKeyConstraint(
            ["category_id", "kind"],
            ["categories.id", "categories.kind"],
            name="fk_transactions_category_kind",
        ),
        CheckConstraint("amount > 0", name="chk_transactions_positive"),
        Index("ix_transactions_user_date", "user_id", "occurred_on"),
        Index("ix_transactions_category_kind", "category_id", "kind"),
    )

    id: Mapped[int] = mapped_column(BIGINT(unsigned=True), primary_key=True)
    user_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True), ForeignKey("users.id", name="fk_transactions_user")
    )
    category_id: Mapped[int] = mapped_column(BIGINT(unsigned=True))
    kind: Mapped[str] = mapped_column(ENUM("income", "expense"))
    amount: Mapped[Decimal] = mapped_column(DECIMAL(12, 2))
    occurred_on: Mapped[date]
    note: Mapped[str | None] = mapped_column(String(255))
    tags: Mapped[list[str]] = mapped_column(JSON, default=list, server_default=text("(JSON_ARRAY())"))
    is_deleted: Mapped[bool] = mapped_column(Boolean, server_default=text("0"))
    created_at: Mapped[datetime] = mapped_column(TIMESTAMP, server_default=text("CURRENT_TIMESTAMP"))
    updated_at: Mapped[datetime] = mapped_column(
        TIMESTAMP,
        server_default=text("CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP"),
        server_onupdate=FetchedValue(),
    )


class Budget(Base):
    __tablename__ = "budgets"
    __table_args__ = (
        UniqueConstraint("user_id", "budget_month", name="uq_budgets_user_month"),
        CheckConstraint("EXTRACT(DAY FROM budget_month) = 1", name="chk_budgets_month_start"),
        CheckConstraint("amount > 0", name="chk_budgets_positive"),
        CheckConstraint("alert_percent BETWEEN 0 AND 100", name="chk_budgets_alert_percent"),
    )

    id: Mapped[int] = mapped_column(BIGINT(unsigned=True), primary_key=True)
    user_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True), ForeignKey("users.id", name="fk_budgets_user")
    )
    budget_month: Mapped[date]
    amount: Mapped[Decimal] = mapped_column(DECIMAL(12, 2))
    alert_percent: Mapped[Decimal] = mapped_column(DECIMAL(5, 2), server_default=text("80.00"))
    created_at: Mapped[datetime] = mapped_column(TIMESTAMP, server_default=text("CURRENT_TIMESTAMP"))
    updated_at: Mapped[datetime] = mapped_column(
        TIMESTAMP,
        server_default=text("CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP"),
        server_onupdate=FetchedValue(),
    )


class LedgerArchive(Base):
    __tablename__ = "ledger_archives"
    __table_args__ = (
        CheckConstraint("EXTRACT(DAY FROM ledger_month) = 1", name="chk_ledger_archives_month_start"),
    )

    user_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True),
        ForeignKey("users.id", name="fk_ledger_archives_user", ondelete="CASCADE"),
        primary_key=True,
    )
    ledger_month: Mapped[date] = mapped_column(primary_key=True)
    archived_at: Mapped[datetime] = mapped_column(TIMESTAMP, server_default=text("CURRENT_TIMESTAMP"))
