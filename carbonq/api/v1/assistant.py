"""
FastAPI Route: Guardrailed AI Reasoning Assistant
POST /api/v1/assistant/chat
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from carbonq.db.session import get_db
from carbonq.db.repository import CarbonRepository
from carbonq.assistant.ollama_client import GuardrailedAssistantService
from carbonq.schemas.contracts import AssistantChatRequest, AssistantChatResponse

router = APIRouter(prefix="/assistant", tags=["AI Assistant"])
assistant_service = GuardrailedAssistantService()


@router.post("/chat", response_model=AssistantChatResponse, status_code=status.HTTP_200_OK)
async def chat_with_auditor(payload: AssistantChatRequest, db: Session = Depends(get_db)):
    """
    Interacts with the Lead Carbon Metrology Auditor model.
    Guarantees zero numerical hallucinations via AST/Regex token verification
    and automatic deterministic circuit breaker fallback.
    """
    repo = CarbonRepository(db)
    contract = payload.contract

    if not contract and payload.calculation_id:
        contract = repo.get_computation_contract(payload.calculation_id)

    if not contract:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Calculation contract not found. Please provide a valid calculation_id or contract payload."
        )

    response = await assistant_service.chat_explain(contract, payload.user_message)
    return response
