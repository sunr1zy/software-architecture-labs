# схема БД (PostgreSQL), совпадает с ERD в отчёте
from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Column,
    Date,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    MetaData,
    Numeric,
    SmallInteger,
    String,
    Table,
    Text,
    UniqueConstraint,
    func,
)

metadata = MetaData()

users = Table(
    "users", metadata,
    Column("id", BigInteger, primary_key=True),
    Column("telegram_id", BigInteger, nullable=False, unique=True),
    Column("full_name", String(200), nullable=False),
    Column("phone", String(20)),
    Column("pd_consent_at", DateTime(timezone=True)),
    Column("is_blocked", Boolean, nullable=False, server_default="false"),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
)

properties = Table(
    "properties", metadata,
    Column("id", BigInteger, primary_key=True),
    Column("landlord_id", ForeignKey("users.id"), nullable=False),
    Column("title", String(100), nullable=False),
    Column("address", String(300), nullable=False),
    Column("kind", Enum("apartment", "room", "house", "commercial", name="property_kind"), nullable=False),
    Column("timezone", String(40), nullable=False, server_default="Europe/Moscow"),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
)

contracts = Table(
    "contracts", metadata,
    Column("id", BigInteger, primary_key=True),
    Column("property_id", ForeignKey("properties.id"), nullable=False),
    Column("starts_on", Date, nullable=False),
    Column("ends_on", Date),
    Column("rent_amount", Numeric(12, 2), nullable=False),
    Column("pay_day", SmallInteger, nullable=False),
    Column("readings_day", SmallInteger, nullable=False),
    Column("utilities_scheme",
           Enum("included", "tenant_pays", "landlord_reimbursed", name="utilities_scheme"), nullable=False),
    Column("status", Enum("draft", "awaiting_tenant", "active", "finished", "terminated",
                          name="contract_status"), nullable=False),
    CheckConstraint("pay_day BETWEEN 1 AND 28 AND readings_day BETWEEN 1 AND 28"),
)

# *..* «договор — арендатор» (соарендаторы, A-09)
contract_tenants = Table(
    "contract_tenants", metadata,
    Column("contract_id", ForeignKey("contracts.id", ondelete="CASCADE"), primary_key=True),
    Column("tenant_id", ForeignKey("users.id"), primary_key=True),
    Column("is_responsible", Boolean, nullable=False, server_default="false"),
)

invitations = Table(
    "invitations", metadata,
    Column("id", BigInteger, primary_key=True),
    Column("contract_id", ForeignKey("contracts.id", ondelete="CASCADE"), nullable=False),
    Column("code", String(32), nullable=False, unique=True),
    Column("expires_at", DateTime(timezone=True), nullable=False),
    Column("used_at", DateTime(timezone=True)),
)

meters = Table(
    "meters", metadata,
    Column("id", BigInteger, primary_key=True),
    Column("property_id", ForeignKey("properties.id", ondelete="CASCADE"), nullable=False),
    Column("kind", Enum("cold_water", "hot_water", "electricity", "gas", "heat", name="meter_kind"),
           nullable=False),
    Column("title", String(60), nullable=False),
    Column("serial_no", String(40), unique=True),
    Column("tariff_rub", Numeric(10, 4), nullable=False),
    Column("is_active", Boolean, nullable=False, server_default="true"),
)

files = Table(
    "files", metadata,
    Column("id", BigInteger, primary_key=True),
    Column("storage_key", String(300), nullable=False, unique=True),
    Column("kind", Enum("meter_photo", "receipt", "utility_bill", name="file_kind"), nullable=False),
    Column("uploaded_by", ForeignKey("users.id"), nullable=False),
    Column("uploaded_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
)

obligations = Table(
    "obligations", metadata,
    Column("id", BigInteger, primary_key=True),
    Column("contract_id", ForeignKey("contracts.id", ondelete="CASCADE"), nullable=False),
    Column("period", Date, nullable=False),
    Column("kind", Enum("rent", "utilities", "meter_readings", name="obligation_kind"), nullable=False),
    Column("amount", Numeric(12, 2)),
    Column("due_date", Date, nullable=False),
    Column("status", Enum("planned", "pending", "overdue", "done", "done_late", "cancelled",
                          name="obligation_status"), nullable=False),
    Column("completed_at", DateTime(timezone=True)),
    UniqueConstraint("contract_id", "period", "kind"),
)

meter_readings = Table(
    "meter_readings", metadata,
    Column("id", BigInteger, primary_key=True),
    Column("meter_id", ForeignKey("meters.id", ondelete="CASCADE"), nullable=False),
    Column("obligation_id", ForeignKey("obligations.id")),
    Column("period", Date, nullable=False),
    Column("value", Numeric(12, 3), nullable=False),
    Column("consumption", Numeric(12, 3), nullable=False),
    Column("amount", Numeric(12, 2), nullable=False),
    Column("source", Enum("photo", "manual", name="reading_source"), nullable=False),
    Column("confidence", Float),
    Column("is_anomaly", Boolean, nullable=False, server_default="false"),
    Column("photo_file_id", ForeignKey("files.id"), unique=True),
    Column("submitted_by", ForeignKey("users.id"), nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
    UniqueConstraint("meter_id", "period"),
)

payment_receipts = Table(
    "payment_receipts", metadata,
    Column("id", BigInteger, primary_key=True),
    Column("obligation_id", ForeignKey("obligations.id"), nullable=False),
    Column("file_id", ForeignKey("files.id"), nullable=False, unique=True),
    Column("purpose", Enum("rent", "utilities", name="receipt_purpose"), nullable=False),
    Column("comment", Text),
    Column("submitted_by", ForeignKey("users.id"), nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
)
