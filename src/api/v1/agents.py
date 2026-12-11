from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional
from src.core.database import get_db
from src.core.auth import get_auth_context, enforce_role, AuthContext
from src.models.agent import AgentRegistryItem
from src.core.security import log_audit_event

router = APIRouter(prefix="/agents", tags=["Agent Registry & Governance"])


class AgentCreateOrUpdate(BaseModel):
    agent_id: str
    name: str
    department: str
    current_autonomy_level: int = 1
    max_allowed_autonomy_level: int = 1
    monthly_budget_usd: float = 100.0
    model_provider: str = "AZURE_OPENAI_US"
    model_name: str = "gpt-4o-mini"


class KillSwitchPayload(BaseModel):
    reason: str
    authorized_by: Optional[str] = None


class PromoteAutonomyPayload(BaseModel):
    target_autonomy_level: int
    eval_accuracy_pct: float = 98.0
    critical_failures: int = 0
    notes: Optional[str] = None


@router.get("")
def list_agents(ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)):
    agents = db.query(AgentRegistryItem).filter(AgentRegistryItem.tenant_id == ctx.tenant_id).all()
    return agents


@router.post("")
def register_or_update_agent(
    payload: AgentCreateOrUpdate,
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    enforce_role(ctx, ["PARTNER", "MANAGER"], "register or update agents")

    agent = db.query(AgentRegistryItem).filter(
        AgentRegistryItem.agent_id == payload.agent_id,
        AgentRegistryItem.tenant_id == ctx.tenant_id,
    ).first()

    if not agent:
        agent = AgentRegistryItem(
            tenant_id=ctx.tenant_id,
            agent_id=payload.agent_id,
            name=payload.name,
            department=payload.department,
            current_autonomy_level=payload.current_autonomy_level,
            max_allowed_autonomy_level=payload.max_allowed_autonomy_level,
            monthly_budget_usd=payload.monthly_budget_usd,
            model_provider=payload.model_provider,
            model_name=payload.model_name,
        )
        db.add(agent)
    else:
        agent.name = payload.name
        agent.department = payload.department
        agent.current_autonomy_level = payload.current_autonomy_level
        agent.max_allowed_autonomy_level = payload.max_allowed_autonomy_level
        agent.monthly_budget_usd = payload.monthly_budget_usd
        agent.model_provider = payload.model_provider
        agent.model_name = payload.model_name

    db.commit()
    db.refresh(agent)
    return agent


@router.post("/{agent_id}/kill")
def activate_kill_switch(
    agent_id: str,
    payload: KillSwitchPayload,
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    enforce_role(ctx, ["PARTNER", "MANAGER"], "activate agent kill switch")

    agent = db.query(AgentRegistryItem).filter(
        AgentRegistryItem.agent_id == agent_id,
        AgentRegistryItem.tenant_id == ctx.tenant_id,
    ).first()
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")

    actor = payload.authorized_by or ctx.user_id
    agent.is_killed = True
    agent.kill_reason = payload.reason
    db.commit()

    log_audit_event(
        db=db,
        tenant_id=ctx.tenant_id,
        actor_type="USER",
        actor_id=actor,
        action="AGENT_KILL_SWITCH_ACTIVATED",
        resource_type="AGENT",
        resource_id=agent.id,
        payload={"agent_id": agent_id, "reason": payload.reason, "role": ctx.role},
    )

    return {"status": "KILLED", "agent_id": agent_id, "reason": payload.reason, "actor": actor}


@router.post("/{agent_id}/revive")
def revive_agent(
    agent_id: str,
    authorized_by: Optional[str] = None,
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    enforce_role(ctx, ["PARTNER", "MANAGER"], "revive killed agent")

    agent = db.query(AgentRegistryItem).filter(
        AgentRegistryItem.agent_id == agent_id,
        AgentRegistryItem.tenant_id == ctx.tenant_id,
    ).first()
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")

    actor = authorized_by or ctx.user_id
    agent.is_killed = False
    agent.kill_reason = None
    db.commit()

    log_audit_event(
        db=db,
        tenant_id=ctx.tenant_id,
        actor_type="USER",
        actor_id=actor,
        action="AGENT_REVIVED",
        resource_type="AGENT",
        resource_id=agent.id,
        payload={"agent_id": agent_id, "role": ctx.role},
    )

    return {"status": "ACTIVE", "agent_id": agent_id, "actor": actor}


@router.post("/{agent_id}/promote")
def promote_agent_autonomy(
    agent_id: str,
    payload: PromoteAutonomyPayload,
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    """
    Promotes an agent's autonomy level (Spec §4 & §8).
    Strictly restricted to PARTNER role, requires 0 critical failures,
    and respects the agent's hard max_allowed_autonomy_level ceiling.
    """
    enforce_role(ctx, ["PARTNER"], "promote agent autonomy level")

    agent = db.query(AgentRegistryItem).filter(
        AgentRegistryItem.agent_id == agent_id,
        AgentRegistryItem.tenant_id == ctx.tenant_id,
    ).first()
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")

    if payload.critical_failures > 0:
        raise HTTPException(status_code=400, detail="Promotion blocked: unresolved critical failures exist.")
    if payload.target_autonomy_level > agent.max_allowed_autonomy_level:
        raise HTTPException(
            status_code=400,
            detail=f"Promotion blocked: target L{payload.target_autonomy_level} exceeds hard ceiling L{agent.max_allowed_autonomy_level}.",
        )

    old_level = agent.current_autonomy_level
    agent.current_autonomy_level = payload.target_autonomy_level
    db.commit()

    log_audit_event(
        db=db,
        tenant_id=ctx.tenant_id,
        actor_type="USER",
        actor_id=ctx.user_id,
        action="AGENT_AUTONOMY_PROMOTED",
        resource_type="AGENT",
        resource_id=agent.id,
        payload={
            "agent_id": agent_id,
            "old_level": old_level,
            "new_level": payload.target_autonomy_level,
            "eval_accuracy_pct": payload.eval_accuracy_pct,
            "notes": payload.notes,
        },
    )

    return {
        "agent_id": agent_id,
        "old_autonomy_level": old_level,
        "current_autonomy_level": agent.current_autonomy_level,
        "approved_by_partner": ctx.user_id,
    }
