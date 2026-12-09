from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from database.connection import get_db
from database.models import Case, User, UserRole
from authentication.audit import log_action
from api.schemas import CaseCreate, CaseOut
from api.dependencies import get_current_user, require_roles

router = APIRouter(prefix="/cases", tags=["Processos"])

@router.get("/", response_model=List[CaseOut])
def list_cases(
    category: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    query = db.query(Case).filter(Case.tenant_id == current_user.tenant_id)
    # Estagiários e advogados plenos não visualizam processos sigilosos
    if current_user.role not in [UserRole.ADMIN, UserRole.SENIOR_LAWYER]:
        query = query.filter(Case.is_confidential == False)
    if category:
        query = query.filter(Case.category == category)
    return query.order_by(Case.created_at.desc()).all()

@router.post("/", response_model=CaseOut)
def create_case(
    payload: CaseCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([UserRole.ADMIN, UserRole.SENIOR_LAWYER, UserRole.LAWYER]))
):
    existing = db.query(Case).filter(Case.case_number == payload.case_number).first()
    if existing:
        raise HTTPException(status_code=400, detail="Número de processo já cadastrado.")

    new_case = Case(tenant_id=current_user.tenant_id, **payload.model_dump())
    db.add(new_case)
    db.commit()
    db.refresh(new_case)

    log_action(db, current_user.tenant_id, "CREATE_CASE", "CASE", current_user.id, str(new_case.id))
    return new_case