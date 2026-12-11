import pytest
from datetime import date
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from src.core.database import Base
from src.models.tenant import Tenant
from src.models.agent import AgentRegistryItem
from src.core.policy_engine import PolicyEngine
from src.compliance.deadline_engine import DeterministicDeadlineEngine
from src.knowledge.retrieval import AuthoritativeRetrievalEngine, KnowledgeDocument
from src.bookkeeping.categorizer import LayeredTransactionCategorizer, BankTransaction
from src.bookkeeping.reconciliation import BankReconciliationEngine, BankFeedItem, GLTransaction
from src.evaluation.eval_harness import EvaluationHarness, GoldenTestCase

TEST_DB_URL = "sqlite:///:memory:"

@pytest.fixture
def db_session():
    engine = create_engine(TEST_DB_URL, connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    session = Session()
    yield session
    session.close()

def test_policy_engine_and_kill_switch(db_session):
    tenant = Tenant(name="Sterling CPA", jurisdiction="US")
    db_session.add(tenant)
    db_session.commit()

    agent = AgentRegistryItem(
        tenant_id=tenant.id,
        agent_id="TAX_FILING_PREPARER",
        name="Tax Filing Drafter",
        department="TAX",
        current_autonomy_level=1,
        max_allowed_autonomy_level=1,
        monthly_budget_usd=200.0,
        current_spend_usd=10.0
    )
    db_session.add(agent)
    db_session.commit()

    # 1. Allowed within L1 bounds
    decision = PolicyEngine.evaluate(
        db=db_session,
        tenant_id=tenant.id,
        agent_id="TAX_FILING_PREPARER",
        action_type="TAX_RETURN_FILING",
        requested_autonomy_level=1
    )
    assert decision.allowed is True
    assert decision.requires_human_approval is True

    # 2. Hard Ceiling Violation: Cannot file at L2 or L3
    violation = PolicyEngine.evaluate(
        db=db_session,
        tenant_id=tenant.id,
        agent_id="TAX_FILING_PREPARER",
        action_type="TAX_RETURN_FILING",
        requested_autonomy_level=3
    )
    assert violation.allowed is False
    assert violation.status_code == "BLOCKED_AUTONOMY"

    # 3. Kill Switch Activation
    agent.is_killed = True
    agent.kill_reason = "Suspected prompt injection pattern detected"
    db_session.commit()

    killed_decision = PolicyEngine.evaluate(
        db=db_session,
        tenant_id=tenant.id,
        agent_id="TAX_FILING_PREPARER",
        action_type="TAX_RETURN_FILING",
        requested_autonomy_level=1
    )
    assert killed_decision.allowed is False
    assert killed_decision.status_code == "BLOCKED_KILLED"

def test_deterministic_deadline_engine():
    # US Calendar: S-Corp tax year 2024 -> Form 1120-S due March 15, 2025.
    # March 15, 2025 was a Saturday, so it rolls to Monday March 17, 2025!
    us_deadlines = DeterministicDeadlineEngine.generate_us_calendar("S_CORP", 2024)
    form1120s = next(d for d in us_deadlines if "Form 1120-S" in d.form_or_obligation)
    assert form1120s.statutory_due_date == "2025-03-15"
    assert form1120s.adjusted_due_date == "2025-03-17" # Weekend roll verified!
    assert "IRC §6072(b)" in form1120s.statutory_authority

    # India Calendar: Assessment Year 2025-26 Non-Audit ITR -> July 31, 2025
    in_deadlines = DeterministicDeadlineEngine.generate_india_calendar("INDIVIDUAL", 2025, is_audit_case=False)
    itr_deadline = next(d for d in in_deadlines if "ITR Filing" in d.form_or_obligation)
    assert "2025-07-31" in itr_deadline.adjusted_due_date
    assert "Section 139(1)" in itr_deadline.statutory_authority

def test_authoritative_knowledge_retrieval():
    engine = AuthoritativeRetrievalEngine([
        KnowledgeDocument(
            id="US-IRC-179",
            title="IRC §179 Expense Election",
            content="Under Section 179, taxpayers may immediately expense qualified depreciable equipment.",
            jurisdiction="US",
            authority_rank=1,
            authority_label="STATUTE",
            citation_reference="IRC §179",
            effective_date="2025-01-01"
        ),
        KnowledgeDocument(
            id="US-BLOG-179",
            title="Blog Commentary on Section 179",
            content="Section 179 expensing is great for buying luxury cars according to informal blog posts.",
            jurisdiction="US",
            authority_rank=5,
            authority_label="COMMENTARY",
            citation_reference="TaxBlog2025",
            effective_date="2025-01-01"
        )
    ])

    # Search for Section 179
    ans = engine.search("Section 179 depreciable expense", jurisdiction="US")
    assert ans.status == "ANSWERED"
    # Highest authority (STATUTE) must be the primary citation!
    assert ans.citations[0].authority_label == "STATUTE"
    assert ans.citations[0].citation_reference == "IRC §179"

    # Unsupported search query must result in NOT_FOUND (No hallucinated tax advice!)
    unsupported = engine.search("Alien space vessel import duties", jurisdiction="US")
    assert unsupported.status == "NOT_FOUND"

def test_bookkeeping_categorizer_and_reconciliation():
    categorizer = LayeredTransactionCategorizer(
        client_history_patterns={"Staples": ("6150", "Office Supplies")}
    )

    # 1. Deterministic Rule
    tx1 = BankTransaction(id="t1", date="2026-02-01", description="Amazon Web Services Cloud", amount=120.0, type="DEBIT")
    res1 = categorizer.categorize(tx1)
    assert res1.resolution_layer == "EXPLICIT_RULE"
    assert res1.account_code == "6040"

    # 2. Client History Match
    tx2 = BankTransaction(id="t2", date="2026-02-02", description="Staples Store #1402", amount=45.0, type="DEBIT")
    res2 = categorizer.categorize(tx2)
    assert res2.resolution_layer == "CLIENT_PATTERN"
    assert res2.account_code == "6150"

    # 3. Reconciliation with Staged Journal Entry
    bank_feed = [
        BankFeedItem(id="b1", date="2026-02-10", description="Monthly Bank Service Fee", amount=35.0, type="DEBIT")
    ]
    gl_entries = [] # Missing in GL books

    rec_report = BankReconciliationEngine.reconcile(
        client_id="c1",
        period="Feb 2026",
        bank_closing_balance=5000.0,
        gl_closing_balance=5035.0,
        bank_feed=bank_feed,
        gl_entries=gl_entries
    )

    assert rec_report.is_fully_reconciled is False
    assert len(rec_report.staged_entries) == 1
    staged = rec_report.staged_entries[0]
    assert staged.status == "STAGED_FOR_APPROVAL" # Staged, not posted!
    assert staged.amount == 35.0
    assert "6120" in staged.debit_account

def test_evaluation_harness_promotion_gate():
    categorizer = LayeredTransactionCategorizer()
    golden_dataset = [
        GoldenTestCase(
            id="g1",
            agent_id="BOOKKEEPING_TRANSACTION_CATEGORIZER",
            description="AWS Cloud invoice",
            severity="CRITICAL",
            inputs={"id": "1", "date": "2026-01-01", "description": "AWS Hosting", "amount": 200.0, "type": "DEBIT"},
            expected_output={"account_code": "6040"}
        ),
        GoldenTestCase(
            id="g2",
            agent_id="BOOKKEEPING_TRANSACTION_CATEGORIZER",
            description="Uber Ride for Client",
            severity="MAJOR",
            inputs={"id": "2", "date": "2026-01-02", "description": "Uber Trip", "amount": 35.0, "type": "DEBIT"},
            expected_output={"account_code": "6210"}
        )
    ]

    summary = EvaluationHarness.evaluate_categorizer(categorizer, golden_dataset, target_autonomy_level=2)
    assert summary.accuracy_percentage == 100.0
    assert summary.critical_failures == 0
    assert summary.meets_promotion_gate is True
