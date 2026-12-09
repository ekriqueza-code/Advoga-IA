from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, EmailStr
from database.models import UserRole, CaseStatus, ItemType, ItemStatus

# --- Auth ---
class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user_name: str
    role: UserRole

class UserOut(BaseModel):
    id: int
    name: str
    email: str
    oab_number: Optional[str]
    role: UserRole
    class Config:
        from_attributes = True

# --- Clients ---
class ClientCreate(BaseModel):
    name: str
    person_type: str  # PF ou PJ
    tax_id: str       # CPF ou CNPJ em texto plano (será criptografado)
    contact: Optional[str] = ""
    notes: Optional[str] = ""

class ClientOut(BaseModel):
    id: int
    name: str
    person_type: str
    tax_id_masked: str
    contact: Optional[str]
    notes: Optional[str]
    created_at: datetime

# --- Cases ---
class CaseCreate(BaseModel):
    client_id: int
    responsible_id: int
    case_number: str
    title: str
    category: str
    court: Optional[str] = ""
    claim_value: float = 0.0
    is_confidential: bool = False
    description: Optional[str] = ""

class CaseOut(BaseModel):
    id: int
    client_id: int
    responsible_id: int
    case_number: str
    title: str
    category: str
    court: Optional[str]
    claim_value: float
    status: CaseStatus
    is_confidential: bool
    description: Optional[str]
    created_at: datetime
    class Config:
        from_attributes = True

# --- Deadlines & Tasks ---
class DeadlineCreate(BaseModel):
    case_id: int
    assigned_to: int
    title: str
    description: Optional[str] = ""
    item_type: ItemType = ItemType.DEADLINE
    due_date: datetime

class DeadlineOut(BaseModel):
    id: int
    case_id: int
    assigned_to: int
    title: str
    description: Optional[str]
    item_type: ItemType
    due_date: datetime
    status: ItemStatus
    ai_suggested: bool
    validated_by: Optional[int]
    validated_at: Optional[datetime]
    class Config:
        from_attributes = True