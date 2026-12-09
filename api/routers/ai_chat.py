from typing import Optional
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session
from database.connection import get_db
from database.models import User
from authentication.audit import log_action
from api.dependencies import get_current_user
from ai_engine.rag_pipeline import retrieve_relevant_chunks, generate_rag_answer

router = APIRouter(prefix="/ai", tags=["Assistente Jurídico RAG"])

class ChatRequest(BaseModel):
    question: str
    case_id: Optional[int] = None

@router.post("/ask")
def ask_jurismind(
    payload: ChatRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    contexts = retrieve_relevant_chunks(
        db=db,
        user=current_user,
        query=payload.question,
        case_id=payload.case_id,
        top_k=5
    )
    response = generate_rag_answer(payload.question, contexts)

    log_action(
        db=db,
        tenant_id=current_user.tenant_id,
        user_id=current_user.id,
        action="AI_RAG_QUERY",
        resource_type="CASE" if payload.case_id else "GLOBAL",
        resource_id=str(payload.case_id) if payload.case_id else None,
        details={"question": payload.question, "sources_count": len(response["sources"])}
    )
    return response