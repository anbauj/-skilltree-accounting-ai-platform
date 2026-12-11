from datetime import datetime, timezone
from typing import Optional, Tuple, Dict, Any
from sqlalchemy.orm import Session
from src.models.audit import AuditLog
from src.models.client import Consent
from src.pipeline.redaction import LayoutAwarePIIRedactor


def _to_naive_utc(dt: datetime) -> datetime:
    if dt.tzinfo is not None:
        return dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt


def log_audit_event(
    db: Session,
    tenant_id: str,
    actor_type: str,
    actor_id: str,
    action: str,
    resource_type: str,
    resource_id: str,
    payload: Optional[dict] = None
) -> AuditLog:
    """
    Appends an immutable, cryptographically hash-chained audit log entry.
    Each row hashes its predecessor's record_hash to guarantee tamper detection.
    """
    last_entry = (
        db.query(AuditLog)
        .filter(AuditLog.tenant_id == tenant_id)
        .order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
        .first()
    )
    prev_hash = last_entry.record_hash if (last_entry and last_entry.record_hash) else "GENESIS"
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    safe_payload = payload or {}

    record_hash = AuditLog.compute_hash(
        prev_hash=prev_hash,
        tenant_id=tenant_id,
        actor_type=actor_type,
        actor_id=actor_id,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        payload=safe_payload,
        created_at_iso=now.isoformat(),
    )

    entry = AuditLog(
        tenant_id=tenant_id,
        actor_type=actor_type,
        actor_id=actor_id,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        payload=safe_payload,
        prev_hash=prev_hash,
        record_hash=record_hash,
        created_at=now,
    )
    db.add(entry)
    db.commit()
    return entry


def verify_audit_chain(db: Session, tenant_id: str) -> Dict[str, Any]:
    """
    Verifies the cryptographic hash chain of all audit logs for a tenant.
    """
    logs = (
        db.query(AuditLog)
        .filter(AuditLog.tenant_id == tenant_id)
        .order_by(AuditLog.created_at.asc(), AuditLog.id.asc())
        .all()
    )
    expected_prev = "GENESIS"
    for idx, entry in enumerate(logs):
        if entry.prev_hash != expected_prev:
            return {
                "valid": False,
                "checked_count": idx,
                "broken_at_id": entry.id,
                "reason": "prev_hash mismatch in chain",
            }
        recomputed = AuditLog.compute_hash(
            prev_hash=entry.prev_hash,
            tenant_id=entry.tenant_id,
            actor_type=entry.actor_type,
            actor_id=entry.actor_id,
            action=entry.action,
            resource_type=entry.resource_type,
            resource_id=entry.resource_id,
            payload=entry.payload or {},
            created_at_iso=entry.created_at.isoformat(),
        )
        if entry.record_hash != recomputed:
            return {
                "valid": False,
                "checked_count": idx,
                "broken_at_id": entry.id,
                "reason": "record_hash integrity failure",
            }
        expected_prev = entry.record_hash

    return {
        "valid": True,
        "checked_count": len(logs),
        "head_hash": expected_prev,
    }


def verify_irc7216_or_dpdp_consent(
    db: Session,
    tenant_id: str,
    client_id: str,
    purpose: str,
    authorized_vendor: str
) -> bool:
    """
    Verifies that active, non-expired, non-revoked consent exists
    prior to sending client data to third-party model inference.
    Normalizes all datetimes to naive UTC for cross-DB accuracy.
    """
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    consents = db.query(Consent).filter(
        Consent.tenant_id == tenant_id,
        Consent.client_id == client_id,
        Consent.purpose == purpose,
        Consent.authorized_vendor == authorized_vendor,
        Consent.is_revoked == False,  # noqa: E712
    ).all()

    for c in consents:
        v_from = _to_naive_utc(c.valid_from)
        v_until = _to_naive_utc(c.valid_until)
        if v_from <= now <= v_until:
            return True
    return False

