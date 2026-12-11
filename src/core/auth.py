import base64
import hashlib
import hmac
import json
import os
import time
from typing import Optional, List
from fastapi import Header, HTTPException
from pydantic import BaseModel

_AUTH_SECRET = os.getenv("AUTH_SECRET_KEY", "accounting-ai-platform-jwt-hmac-secret-2026").encode("utf-8")


class AuthContext(BaseModel):
    tenant_id: str
    user_id: str
    email: str
    full_name: str
    role: str  # 'PARTNER', 'MANAGER', 'SENIOR', 'STAFF', 'BOOKKEEPER'
    authenticated_via: str  # 'BEARER_TOKEN' or 'DEV_HEADER'


def issue_session_token(
    tenant_id: str,
    user_id: str,
    email: str,
    role: str = "PARTNER",
    full_name: str = "Sarah Jenkins, CPA",
    ttl_seconds: int = 86400,
) -> str:
    payload = {
        "tenant_id": tenant_id,
        "user_id": user_id,
        "email": email,
        "role": role.upper(),
        "full_name": full_name,
        "exp": int(time.time()) + ttl_seconds,
    }
    body = base64.urlsafe_b64encode(json.dumps(payload, separators=(",", ":")).encode("utf-8")).decode("ascii")
    sig = hmac.new(_AUTH_SECRET, body.encode("ascii"), hashlib.sha256).hexdigest()
    return f"{body}.{sig}"


def verify_session_token(token: str) -> AuthContext:
    if "." not in token:
        raise HTTPException(status_code=401, detail="Malformed session token")
    body, sig = token.rsplit(".", 1)
    expected_sig = hmac.new(_AUTH_SECRET, body.encode("ascii"), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(sig, expected_sig):
        raise HTTPException(status_code=401, detail="Invalid token signature")
    try:
        data = json.loads(base64.urlsafe_b64decode(body.encode("ascii")).decode("utf-8"))
    except Exception:
        raise HTTPException(status_code=401, detail="Corrupted token payload")
    if data.get("exp", 0) < int(time.time()):
        raise HTTPException(status_code=401, detail="Session token expired")
    return AuthContext(
        tenant_id=data["tenant_id"],
        user_id=data["user_id"],
        email=data.get("email", "user@firm.cpa"),
        full_name=data.get("full_name", data["user_id"]),
        role=data.get("role", "STAFF").upper(),
        authenticated_via="BEARER_TOKEN",
    )


def get_auth_context(
    authorization: Optional[str] = Header(None),
    x_tenant_id: Optional[str] = Header(None),
    x_user_id: Optional[str] = Header(None),
    x_user_role: Optional[str] = Header(None),
) -> AuthContext:
    """
    Resolves verified tenant & user context from Bearer token first.
    Falls back to X-Tenant-ID header in local dev/test mode unless STRICT_AUTH=true.
    """
    if authorization and authorization.lower().startswith("bearer "):
        raw_token = authorization.split(" ", 1)[1].strip()
        return verify_session_token(raw_token)

    if os.getenv("STRICT_AUTH", "false").lower() in ("true", "1"):
        raise HTTPException(status_code=401, detail="Bearer authentication token required")

    if not x_tenant_id:
        raise HTTPException(status_code=401, detail="Authentication required (Bearer token or X-Tenant-ID)")

    return AuthContext(
        tenant_id=x_tenant_id,
        user_id=x_user_id or "sarah.jenkins@apexcpa.com",
        email=x_user_id or "sarah.jenkins@apexcpa.com",
        full_name="Sarah Jenkins, CPA",
        role=(x_user_role or "PARTNER").upper(),
        authenticated_via="DEV_HEADER",
    )


def enforce_role(ctx: AuthContext, allowed_roles: List[str], action_description: str = "perform this action") -> None:
    normalized = [r.upper() for r in allowed_roles]
    if ctx.role.upper() not in normalized:
        raise HTTPException(
            status_code=403,
            detail=f"RBAC Denial: Role '{ctx.role}' is not authorized to {action_description}. Required: {normalized}",
        )
