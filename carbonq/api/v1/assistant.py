"""
FastAPI Route: Guardrailed AI Reasoning Assistant
POST /api/v1/assistant/chat
"""

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from carbonq.api.rate_limit import limiter
from carbonq.assistant.ollama_client import GuardrailedAssistantService
from carbonq.core.security import require_identity
from carbonq.db.models import AssistantMessage, AssistantSession
from carbonq.db.repository import CarbonRepository
from carbonq.db.session import get_db
from carbonq.schemas.contracts import AssistantChatRequest, AssistantChatResponse

router = APIRouter(prefix="/assistant", tags=["AI Assistant"])
assistant_service = GuardrailedAssistantService()


@router.post("/chat", response_model=AssistantChatResponse, status_code=status.HTTP_200_OK)
@limiter.limit("20/minute")
async def chat_with_auditor(
    payload: AssistantChatRequest,
    request: Request,
    db: Session = Depends(get_db),
    identity: dict = Depends(require_identity),
):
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
            detail="Calculation contract not found. Please provide a valid calculation_id or contract payload.",
        )

    caller_id = str(identity.get("sub", ""))
    caller_role = str(identity.get("role", "USER"))
    if caller_id != "dev-anonymous" and caller_role not in ("ADMIN", "AUDITOR"):
        if caller_id != str(contract.user_id):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied: calculation contract belongs to another user",
            )

    response = await assistant_service.chat_explain(contract, payload.user_message)

    # Persist session transcript (assistant explains numbers, never invents them).
    try:
        session = AssistantSession(
            user_id=str(contract.user_id), calculation_id=payload.calculation_id
        )
        db.add(session)
        db.flush()
        db.add_all(
            [
                AssistantMessage(
                    session_id=str(session.id), role="user", content=payload.user_message
                ),
                AssistantMessage(
                    session_id=str(session.id),
                    role="assistant",
                    content=response.response_text,
                    guardrail_status=response.guardrail_status,
                ),
            ]
        )
        db.commit()
    except Exception:
        db.rollback()

    return response
