from typing import List
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from database.connection import get_db
from database.models import Client, User, UserRole
from authentication.security import encrypt_sensitive_data, decrypt_sensitive_data
from authentication.audit import log_action
from api.schemas import ClientCreate, ClientOut
from api.dependencies import get_current_user, require_roles

router = APIRouter(prefix="/clients", tags=["Clientes"])

def _mask_tax_id(raw_id: str, role: UserRole) -> str:
    if role in [UserRole.ADMIN, UserRole.SENIOR_LAWYER]:
        return raw_id
    return f"***.***.***-{raw_id[-2:]}" if len(raw_id) >= 4 else "***"

@router.get("/", response_model=List[ClientOut])
def list_clients(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    clients = db.query(Client).filter(Client.tenant_id == current_user.tenant_id).all()
    result = []
    for c in clients:
        decrypted_id = decrypt_sensitive_data(c.encrypted_tax_id)
        decrypted_contact = decrypt_sensitive_data(c.encrypted_contact) if current_user.role != UserRole.INTERN else "Restrito (LGPD)"
        result.append(ClientOut(
            id=c.id,
            name=c.name,
            person_type=c.person_type,
            tax_id_masked=_mask_tax_id(decrypted_id, current_user.role),
            contact=decrypted_contact,
            notes=c.notes,
            created_at=c.created_at
        ))
    return result

@router.post("/", response_model=ClientOut)
def create_client(
    payload: ClientCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([UserRole.ADMIN, UserRole.SENIOR_LAWYER, UserRole.LAWYER]))
):
    new_client = Client(
        tenant_id=current_user.tenant_id,
        name=payload.name,
        person_type=payload.person_type,
        encrypted_tax_id=encrypt_sensitive_data(payload.tax_id),
        encrypted_contact=encrypt_sensitive_data(payload.contact or ""),
        notes=payload.notes
    )
    db.add(new_client)
    db.commit()
    db.refresh(new_client)

    log_action(db, current_user.tenant_id, "CREATE_CLIENT", "CLIENT", current_user.id, str(new_client.id))
    return ClientOut(
        id=new_client.id,
        name=new_client.name,
        person_type=new_client.person_type,
        tax_id_masked=_mask_tax_id(payload.tax_id, current_user.role),
        contact=payload.contact,
        notes=new_client.notes,
        created_at=new_client.created_at
    )