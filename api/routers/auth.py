import uuid
from fastapi import APIRouter, Depends, HTTPException, status, Request
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel, EmailStr
from sqlalchemy.orm import Session
from database.connection import get_db
from database.models import User, Tenant, UserRole
from authentication.security import verify_password, create_access_token, hash_password
from authentication.audit import log_action
from api.schemas import TokenResponse, UserOut
from api.dependencies import get_current_user

router = APIRouter(prefix="/auth", tags=["Autenticação"])

class RegisterRequest(BaseModel):
    name: str
    email: EmailStr
    password: str
    oab_number: str | None = None

@router.post("/register", status_code=status.HTTP_201_CREATED)
def register_demo_user(payload: RegisterRequest, request: Request, db: Session = Depends(get_db)):
    existing = db.query(User).filter(User.email == payload.email).first()
    if existing:
        raise HTTPException(status_code=400, detail="Este e-mail já está cadastrado.")

    # Cria um escritório (Tenant) exclusivo e isolado para este cliente/demo
    cnpj_demo = f"DEMO-{uuid.uuid4().hex[:12].upper()}"
    new_tenant = Tenant(
        name=f"Escritório {payload.name}",
        cnpj=cnpj_demo
    )
    db.add(new_tenant)
    db.flush()

    new_user = User(
        tenant_id=new_tenant.id,
        name=payload.name,
        email=payload.email,
        oab_number=payload.oab_number,
        password_hash=hash_password(payload.password),
        role=UserRole.LAWYER,
        is_active=True
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    log_action(
        db=db,
        tenant_id=new_tenant.id,
        user_id=new_user.id,
        action="REGISTER_TENANT_USER",
        resource_type="USER",
        resource_id=str(new_user.id),
        ip_address=request.client.host if request.client else None
    )
    return {"message": "Conta criada com sucesso", "tenant_id": new_tenant.id, "email": new_user.email}

@router.post("/login", response_model=TokenResponse)
def login(request: Request, form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == form_data.username).first()
    if not user or not verify_password(form_data.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="E-mail ou senha incorretos.")

    token = create_access_token(data={"sub": user.email, "role": user.role.value, "tenant_id": user.tenant_id})
    log_action(
        db=db,
        tenant_id=user.tenant_id,
        user_id=user.id,
        action="LOGIN_SUCCESS",
        resource_type="USER",
        resource_id=str(user.id),
        ip_address=request.client.host if request.client else None
    )
    return TokenResponse(access_token=token, user_name=user.name, role=user.role)

@router.get("/me", response_model=UserOut)
def read_current_user(current_user: User = Depends(get_current_user)):
    return current_user
