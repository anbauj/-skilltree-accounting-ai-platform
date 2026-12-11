from sqlalchemy import String, Numeric, Boolean, JSON, Integer
from sqlalchemy.orm import Mapped, mapped_column
from src.core.database import BaseModel

class AgentRegistryItem(BaseModel):
    """
    Registry item defining each agent's identity, version, allowed autonomy,
    budget constraints, and kill switch.
    """
    __tablename__ = "agent_registry"

    agent_id: Mapped[str] = mapped_column(String(100), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    department: Mapped[str] = mapped_column(String(100), nullable=False) # DOCUMENTS, DEADLINES, KNOWLEDGE, BOOKKEEPING, TAX, BILLING, OPS
    version: Mapped[str] = mapped_column(String(50), default="1.0.0")
    
    current_autonomy_level: Mapped[int] = mapped_column(Integer, default=1) # 0=Suggest, 1=Prepare, 2=Internal reversible, 3=External approved, 4=Autonomous
    max_allowed_autonomy_level: Mapped[int] = mapped_column(Integer, default=1) # Hard safety ceiling
    
    is_killed: Mapped[bool] = mapped_column(Boolean, default=False)
    kill_reason: Mapped[str] = mapped_column(String(512), nullable=True)
    
    monthly_budget_usd: Mapped[float] = mapped_column(Numeric(10, 2), default=100.00)
    current_spend_usd: Mapped[float] = mapped_column(Numeric(10, 2), default=0.00)
    
    model_provider: Mapped[str] = mapped_column(String(50), default="AZURE_OPENAI_US")
    model_name: Mapped[str] = mapped_column(String(100), default="gpt-4o-mini")
    config_metadata: Mapped[dict] = mapped_column(JSON, default=dict)
