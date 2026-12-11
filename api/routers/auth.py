import uuid
from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException, status, Request
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel, EmailStr
from sqlalchemy import text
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

class AdminUpdatePlanRequest(BaseModel):
    user_id: int
    plano: str
    dias: int

@router.post("/register", status_code=status.HTTP_201_CREATED)
def register_demo_user(payload: RegisterRequest, request: Request, db: Session = Depends(get_db)):
    existing = db.query(User).filter(User.email == payload.email).first()
    if existing:
        raise HTTPException(status_code=400, detail="Este e-mail já está cadastrado.")

    cnpj_demo = f"DEMO-{uuid.uuid4().hex[:12].upper()}"
    new_tenant = Tenant(name=f"Escritório {payload.name}", cnpj=cnpj_demo)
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

    # Grava os campos de plano e validade de 7 dias no Supabase
    try:
        db.execute(
            text("UPDATE users SET plano = 'trial', data_inicio_trial = NOW(), validade_acesso = NOW() + INTERVAL '7 days' WHERE id = :uid"),
            {"uid": new_user.id}
        )
        db.commit()
    except Exception:
        db.rollback()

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

@router.post("/login")
def login(request: Request, form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == form_data.username).first()
    if not user or not verify_password(form_data.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="E-mail ou senha incorretos.")

    plano = "vitalicio_admin" if user.role == UserRole.ADMIN else "trial"
    validade_iso = None
    try:
        row = db.execute(text("SELECT plano, validade_acesso FROM users WHERE id = :uid"), {"uid": user.id}).fetchone()
        if row:
            if row[0]:
                plano = row[0]
            if row[1]:
                validade_iso = row[1].isoformat() if hasattr(row[1], "isoformat") else str(row[1])
    except Exception:
        pass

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
    return {
        "access_token": token,
        "token_type": "bearer",
        "user_name": user.name,
        "role": user.role.value,
        "plano": plano,
        "validade_acesso": validade_iso
    }

@router.get("/me", response_model=UserOut)
def read_current_user(current_user: User = Depends(get_current_user)):
    return current_user

# ==========================================
# ROTAS ADMINISTRATIVAS (APENAS ADMIN)
# ==========================================
@router.get("/admin/users")
def list_all_users(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if current_user.role != UserRole.ADMIN:
        raise HTTPException(status_code=403, detail="Acesso restrito ao administrador.")

    rows = db.execute(text("""
        SELECT u.id, u.name, u.email, u.oab_number, u.role, u.is_active,
               t.name AS tenant_name, u.plano, u.validade_acesso, u.created_at
        FROM users u
        LEFT JOIN tenants t ON t.id = u.tenant_id
        ORDER BY u.id DESC
    """)).fetchall()

    resultado = []
    for r in rows:
        resultado.append({
            "id": r[0],
            "nome": r[1],
            "email": r[2],
            "oab": r[3] or "-",
            "perfil": str(r[4]),
            "ativo": r[5],
            "escritorio": r[6] or "-",
            "plano": r[7] or "trial",
            "validade": r[8].strftime("%d/%m/%Y") if hasattr(r[8], "strftime") and r[8] else str(r[8] or "-"),
            "criado_em": r[9].strftime("%d/%m/%Y") if hasattr(r[9], "strftime") and r[9] else str(r[9] or "-")
        })
    return resultado

@router.post("/admin/update-plan")
def update_user_plan(payload: AdminUpdatePlanRequest, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if current_user.role != UserRole.ADMIN:
        raise HTTPException(status_code=403, detail="Acesso restrito ao administrador.")

    nova_validade = datetime.now(timezone.utc) + timedelta(days=payload.dias)
    ativo = payload.dias > 0

    db.execute(
        text("UPDATE users SET plano = :plano, validade_acesso = :val, is_active = :ativo WHERE id = :uid"),
        {"plano": payload.plano, "val": nova_validade, "ativo": ativo, "uid": payload.user_id}
    )
    db.commit()
    return {"message": "Plano atualizado com sucesso!", "nova_validade": nova_validade.isoformat()}
