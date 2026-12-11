from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from typing import Optional
from src.core.database import get_db
from src.core.auth import get_auth_context, AuthContext
from src.core.security import verify_audit_chain
from src.models.audit import AuditLog

router = APIRouter(prefix="/audit", tags=["Audit Logs"])


@router.get("")
def list_audit_logs(
    resource_id: Optional[str] = None,
    action: Optional[str] = None,
    limit: int = 50,
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    query = db.query(AuditLog).filter(AuditLog.tenant_id == ctx.tenant_id)
    if resource_id:
        query = query.filter(AuditLog.resource_id == resource_id)
    if action:
        query = query.filter(AuditLog.action == action)
    logs = query.order_by(AuditLog.created_at.desc(), AuditLog.id.desc()).limit(limit).all()

    return [
        {
            "id": l.id,
            "actor_type": l.actor_type,
            "actor_id": l.actor_id,
            "action": l.action,
            "resource_type": l.resource_type,
            "resource_id": l.resource_id,
            "payload": l.payload,
            "prev_hash": l.prev_hash,
            "record_hash": l.record_hash,
            "created_at": l.created_at,
        }
        for l in logs
    ]


@router.get("/verify")
def verify_tenant_audit_chain(
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    """
    Verifies the SHA-256 hash chain across all audit logs for this tenant.
    """
    return verify_audit_chain(db=db, tenant_id=ctx.tenant_id)
