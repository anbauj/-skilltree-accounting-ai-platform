from fastapi import APIRouter
from src.api.v1.documents import router as documents_router
from src.api.v1.reviews import router as reviews_router
from src.api.v1.consents import router as consents_router
from src.api.v1.audit import router as audit_router
from src.api.v1.agents import router as agents_router
from src.api.v1.compliance import router as compliance_router
from src.api.v1.knowledge import router as knowledge_router
from src.api.v1.bookkeeping import router as bookkeeping_router
from src.api.v1.dashboard import router as dashboard_router

api_router = APIRouter()
api_router.include_router(documents_router)
api_router.include_router(reviews_router)
api_router.include_router(consents_router)
api_router.include_router(audit_router)
api_router.include_router(agents_router)
api_router.include_router(compliance_router)
api_router.include_router(knowledge_router)
api_router.include_router(bookkeeping_router)
api_router.include_router(dashboard_router)
