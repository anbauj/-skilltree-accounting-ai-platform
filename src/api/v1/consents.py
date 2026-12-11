from datetime import datetime, timezone, timedelta
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional
from src.core.database import get_db
from src.core.auth import get_auth_context, enforce_role, AuthContext
from src.models.client import Client, Consent
from src.core.security import log_audit_event

router = APIRouter(prefix="/consents", tags=["Consents (IRC §7216 / DPDP)"])


class ConsentCreate(BaseModel):
    client_id: str
    purpose: str = "AI_DOCUMENT_EXTRACTION"
    authorized_vendor: str = "AZURE_OPENAI_US"
    valid_days: int = 365
    signed_by: str


class ConsentRevokePayload(BaseModel):
    reason: Optional[str] = "Revoked by client or managing partner under IRC §7216 / DPDP Act 2023"


@router.get("")
def list_all_tenant_consents(
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    """Lists all IRC §7216 / DPDP Act 2023 consent records for the authenticated tenant."""
    consents = (
        db.query(Consent)
        .filter(Consent.tenant_id == ctx.tenant_id)
        .order_by(Consent.created_at.desc())
        .all()
    )
    clients = {
        c.id: c
        for c in db.query(Client).filter(Client.tenant_id == ctx.tenant_id).all()
    }
    now = datetime.now(timezone.utc).replace(tzinfo=None)

    out = []
    for c in consents:
        cl = clients.get(c.client_id)
        v_until = c.valid_until.replace(tzinfo=None) if (c.valid_until and c.valid_until.tzinfo) else c.valid_until
        is_expired = bool(v_until and v_until < now)
        status = "REVOKED" if c.is_revoked else ("EXPIRED" if is_expired else "ACTIVE")
        out.append({
            "id": c.id,
            "client_id": c.client_id,
            "client_name": cl.name if cl else c.client_id,
            "entity_type": cl.entity_type if cl else "S_CORP",
            "purpose": c.purpose,
            "authorized_vendor": c.authorized_vendor,
            "valid_from": c.valid_from,
            "valid_until": c.valid_until,
            "signed_by": c.signed_by,
            "is_revoked": bool(c.is_revoked),
            "status": status,
        })
    return out


@router.post("")
def create_consent(
    payload: ConsentCreate,
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    enforce_role(ctx, ["PARTNER", "MANAGER", "SENIOR", "STAFF"], "record client IRC §7216 / DPDP consent")
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    consent = Consent(
        tenant_id=ctx.tenant_id,
        client_id=payload.client_id,
        purpose=payload.purpose,
        authorized_vendor=payload.authorized_vendor,
        valid_from=now,
        valid_until=now + timedelta(days=payload.valid_days),
        signed_by=payload.signed_by,
        is_revoked=False,
    )
    db.add(consent)
    db.commit()
    db.refresh(consent)

    log_audit_event(
        db=db,
        tenant_id=ctx.tenant_id,
        actor_type="USER",
        actor_id=ctx.user_id,
        action="CONSENT_RECORDED",
        resource_type="CONSENT",
        resource_id=consent.id,
        payload={
            "client_id": payload.client_id,
            "purpose": payload.purpose,
            "vendor": payload.authorized_vendor,
            "signed_by": payload.signed_by,
        },
    )

    return {
        "id": consent.id,
        "client_id": consent.client_id,
        "purpose": consent.purpose,
        "authorized_vendor": consent.authorized_vendor,
        "valid_until": consent.valid_until,
        "signed_by": consent.signed_by,
        "is_revoked": consent.is_revoked,
    }


@router.get("/client/{client_id}")
def list_client_consents(
    client_id: str,
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    consents = db.query(Consent).filter(
        Consent.client_id == client_id,
        Consent.tenant_id == ctx.tenant_id,
    ).all()
    return consents


@router.post("/{consent_id}/revoke")
def revoke_client_consent(
    consent_id: str,
    payload: Optional[ConsentRevokePayload] = None,
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    """
    Revokes an IRC §7216 / DPDP consent record immediately.
    Once revoked, PolicyEngine fails closed and blocks any AI extraction for this client.
    """
    enforce_role(ctx, ["PARTNER", "MANAGER"], "revoke client IRC §7216 / DPDP consent")
    consent = db.query(Consent).filter(
        Consent.id == consent_id,
        Consent.tenant_id == ctx.tenant_id,
    ).first()
    if not consent:
        raise HTTPException(status_code=404, detail="Consent record not found")

    reason = (payload.reason if payload else None) or "Revoked by authorized partner"
    consent.is_revoked = True
    db.commit()

    log_audit_event(
        db=db,
        tenant_id=ctx.tenant_id,
        actor_type="USER",
        actor_id=ctx.user_id,
        action="CONSENT_REVOKED",
        resource_type="CONSENT",
        resource_id=consent.id,
        payload={"client_id": consent.client_id, "reason": reason, "role": ctx.role},
    )

    return {
        "id": consent.id,
        "client_id": consent.client_id,
        "is_revoked": True,
        "status": "REVOKED",
        "reason": reason,
    }


@router.post("/{consent_id}/restore")
def restore_client_consent(
    consent_id: str,
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    """Restores a previously revoked IRC §7216 / DPDP consent record."""
    enforce_role(ctx, ["PARTNER", "MANAGER"], "restore client IRC §7216 / DPDP consent")
    consent = db.query(Consent).filter(
        Consent.id == consent_id,
        Consent.tenant_id == ctx.tenant_id,
    ).first()
    if not consent:
        raise HTTPException(status_code=404, detail="Consent record not found")

    consent.is_revoked = False
    db.commit()

    log_audit_event(
        db=db,
        tenant_id=ctx.tenant_id,
        actor_type="USER",
        actor_id=ctx.user_id,
        action="CONSENT_RESTORED",
        resource_type="CONSENT",
        resource_id=consent.id,
        payload={"client_id": consent.client_id, "role": ctx.role},
    )

    return {
        "id": consent.id,
        "client_id": consent.client_id,
        "is_revoked": False,
        "status": "ACTIVE",
    }
