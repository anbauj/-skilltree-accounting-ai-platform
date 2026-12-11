from typing import Optional, Dict, Any
from pydantic import BaseModel
from sqlalchemy.orm import Session
from src.models.agent import AgentRegistryItem
from src.core.security import verify_irc7216_or_dpdp_consent, log_audit_event

class PolicyDecision(BaseModel):
    allowed: bool
    status_code: str # 'ALLOWED', 'BLOCKED_KILLED', 'BLOCKED_BUDGET', 'BLOCKED_AUTONOMY', 'BLOCKED_CONSENT'
    reason: str
    effective_autonomy_level: int
    requires_human_approval: bool
    required_role: Optional[str] = None

class PolicyEngine:
    """
    Evaluates policy rules before any agent execution or external action.
    Enforces least privilege, regulatory consents, autonomy ceilings, and kill switches.
    """

    # Hard regulatory limits (Section 4 of spec)
    HARD_CEILINGS = {
        "TAX_RETURN_FILING": 1,        # Never above L1
        "TAX_RETURN_SIGNING": 1,       # Never above L1
        "FUND_RELEASE": 1,             # Never above L1
        "TAX_CONCLUSION": 1,           # Never above L1
        "AUDIT_OPINION": 1,            # Never above L1
        "EXTERNAL_CLIENT_EMAIL": 3,    # Never above L3 (Needs approval)
        "POST_TO_LEDGER": 3,           # Never above L3 (Staged entry)
        "INTERNAL_DOC_CLASSIFY": 2,    # Reversible internal
        "INTERNAL_DOC_FILE": 2,        # Reversible internal
        "DEADLINE_DIGEST": 4           # Autonomous low-risk
    }

    @classmethod
    def evaluate(
        cls,
        db: Session,
        tenant_id: str,
        agent_id: str,
        action_type: str,
        requested_autonomy_level: int,
        client_id: Optional[str] = None,
        data_class: str = "CONFIDENTIAL", # 'PUBLIC', 'INTERNAL', 'CONFIDENTIAL', 'TAX_RETURN_INFO'
        user_role: Optional[str] = None
    ) -> PolicyDecision:
        # 1. Fetch agent from registry
        agent = db.query(AgentRegistryItem).filter(
            AgentRegistryItem.agent_id == agent_id,
            AgentRegistryItem.tenant_id == tenant_id
        ).first()

        if not agent:
            return PolicyDecision(
                allowed=False,
                status_code="AGENT_NOT_FOUND",
                reason=f"Agent '{agent_id}' is not registered in this tenant.",
                effective_autonomy_level=0,
                requires_human_approval=True
            )

        # 2. Check Agent Kill Switch
        if agent.is_killed:
            return PolicyDecision(
                allowed=False,
                status_code="BLOCKED_KILLED",
                reason=f"Agent '{agent_id}' is halted by kill switch: {agent.kill_reason}",
                effective_autonomy_level=0,
                requires_human_approval=True
            )

        # 3. Check Monthly Spend Cap
        if float(agent.current_spend_usd) >= float(agent.monthly_budget_usd):
            return PolicyDecision(
                allowed=False,
                status_code="BLOCKED_BUDGET",
                reason=f"Agent '{agent_id}' has reached its monthly spend cap of ${agent.monthly_budget_usd:.2f}.",
                effective_autonomy_level=0,
                requires_human_approval=True
            )

        # 4. Check Regulatory & System Hard Ceilings
        ceiling = cls.HARD_CEILINGS.get(action_type, agent.max_allowed_autonomy_level)
        effective_level = min(agent.current_autonomy_level, requested_autonomy_level, ceiling)

        if requested_autonomy_level > ceiling:
            return PolicyDecision(
                allowed=False,
                status_code="BLOCKED_AUTONOMY",
                reason=f"Action '{action_type}' has a hard safety ceiling of L{ceiling}. Requested L{requested_autonomy_level} is prohibited.",
                effective_autonomy_level=effective_level,
                requires_human_approval=True,
                required_role="PARTNER" if ceiling <= 1 else "MANAGER"
            )

        # 5. Check Client Consent (IRC §7216 / DPDP) if data_class touches tax/financial records
        if data_class in ("TAX_RETURN_INFO", "CONFIDENTIAL") and client_id:
            has_consent = verify_irc7216_or_dpdp_consent(
                db=db,
                tenant_id=tenant_id,
                client_id=client_id,
                purpose="AI_DOCUMENT_EXTRACTION",
                authorized_vendor=agent.model_provider
            )
            if not has_consent:
                return PolicyDecision(
                    allowed=False,
                    status_code="BLOCKED_CONSENT",
                    reason=f"Missing valid IRC §7216 / DPDP consent for client {client_id} and vendor {agent.model_provider}.",
                    effective_autonomy_level=0,
                    requires_human_approval=True
                )

        # 6. Determine human gate requirement
        # L0, L1, L3 always require human approval before applying
        requires_approval = effective_level in (0, 1, 3)

        return PolicyDecision(
            allowed=True,
            status_code="ALLOWED",
            reason="Policy checks passed successfully.",
            effective_autonomy_level=effective_level,
            requires_human_approval=requires_approval,
            required_role="STAFF" if effective_level >= 2 else "SENIOR"
        )
