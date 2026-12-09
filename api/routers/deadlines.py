from datetime import datetime, timezone
from typing import List
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from database.connection import get_db
from database.models import DeadlineTask, ItemStatus, User, UserRole
from authentication.audit import log_action
from api.schemas import DeadlineCreate, DeadlineOut
from api.dependencies import get_current_user, require_roles

router = APIRouter(prefix="/deadlines", tags=["Prazos e Tarefas"])

@router.get("/", response_model=List[DeadlineOut])
def list_deadlines(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return (
        db.query(DeadlineTask)
        .filter(DeadlineTask.tenant_id == current_user.tenant_id)
        .order_by(DeadlineTask.due_date.asc())
        .all()
    )

@router.post("/", response_model=DeadlineOut)
def create_deadline(payload: DeadlineCreate, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    item = DeadlineTask(
        tenant_id=current_user.tenant_id,
        **payload.model_dump(),
        status=ItemStatus.OPEN,
        ai_suggested=False,
        validated_by=current_user.id,
        validated_at=datetime.now(timezone.utc)
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    log_action(db, current_user.tenant_id, "CREATE_DEADLINE", "DEADLINE", current_user.id, str(item.id))
    return item

@router.patch("/{item_id}/validate", response_model=DeadlineOut)
def validate_ai_deadline(
    item_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([UserRole.ADMIN, UserRole.SENIOR_LAWYER, UserRole.LAWYER]))
):
    """Regra crítica: Apenas um advogado pode confirmar um prazo sugerido pela IA."""
    item = db.query(DeadlineTask).filter(
        DeadlineTask.id == item_id,
        DeadlineTask.tenant_id == current_user.tenant_id
    ).first()
    if not item:
        raise HTTPException(status_code=404, detail="Prazo/Tarefa não encontrado.")

    item.status = ItemStatus.OPEN
    item.validated_by = current_user.id
    item.validated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(item)

    log_action(db, current_user.tenant_id, "VALIDATE_AI_DEADLINE", "DEADLINE", current_user.id, str(item.id))
    return item