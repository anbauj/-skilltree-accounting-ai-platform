import hashlib
import json
import uuid
from datetime import datetime, timezone
from sqlalchemy import String, DateTime, JSON, event
from sqlalchemy.orm import Mapped, mapped_column
from src.core.database import Base


def utcnow_naive() -> datetime:
    """Consistent UTC datetime stored without tz offset drift across SQLite/Postgres."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class AuditLog(Base):
    """
    Append-only, hash-chained immutable audit log for compliance, insurer reviews, and regulatory audits.
    Any attempt to UPDATE or DELETE rows is blocked at the ORM event layer.
    """
    __tablename__ = "audit_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    tenant_id: Mapped[str] = mapped_column(String(36), index=True, nullable=False)
    actor_type: Mapped[str] = mapped_column(String(50), nullable=False)  # 'SYSTEM', 'AGENT', 'USER'
    actor_id: Mapped[str] = mapped_column(String(255), nullable=False)
    action: Mapped[str] = mapped_column(String(100), nullable=False)
    resource_type: Mapped[str] = mapped_column(String(50), nullable=False)
    resource_id: Mapped[str] = mapped_column(String(36), nullable=False)
    payload: Mapped[dict] = mapped_column(JSON, default=dict)
    prev_hash: Mapped[str] = mapped_column(String(64), default="GENESIS", nullable=False)
    record_hash: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow_naive, index=True)

    @staticmethod
    def compute_hash(
        prev_hash: str,
        tenant_id: str,
        actor_type: str,
        actor_id: str,
        action: str,
        resource_type: str,
        resource_id: str,
        payload: dict,
        created_at_iso: str,
    ) -> str:
        canonical_payload = json.dumps(payload or {}, sort_keys=True, default=str)
        raw = f"{prev_hash}|{tenant_id}|{actor_type}|{actor_id}|{action}|{resource_type}|{resource_id}|{canonical_payload}|{created_at_iso}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()


@event.listens_for(AuditLog, "before_update")
def _forbid_audit_update(mapper, connection, target):
    raise PermissionError("Immutable AuditLog violation: UPDATE is prohibited on audit_logs.")


@event.listens_for(AuditLog, "before_delete")
def _forbid_audit_delete(mapper, connection, target):
    raise PermissionError("Immutable AuditLog violation: DELETE is prohibited on audit_logs.")
