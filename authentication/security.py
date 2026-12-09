from datetime import datetime, timedelta, timezone
from typing import Optional
from jose import jwt, JWTError
from passlib.context import CryptContext
from cryptography.fernet import Fernet
from config.settings import get_settings

settings = get_settings()
pwd_context = CryptContext(schemes=["pbkdf2_sha256", "bcrypt"], deprecated="auto")
cipher_suite = Fernet(settings.ENCRYPTION_KEY.encode())

def hash_password(password: str) -> str:
    return pwd_context.hash(password)

def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)

def encrypt_sensitive_data(plain_text: str) -> str:
    """Criptografa PII (CPF, CNPJ, etc.) antes de persistir no banco (LGPD)."""
    if not plain_text:
        return ""
    return cipher_suite.encrypt(plain_text.encode()).decode()

def decrypt_sensitive_data(cipher_text: str) -> str:
    """Descriptografa PII apenas para usuários autorizados."""
    if not cipher_text:
        return ""
    return cipher_suite.decrypt(cipher_text.encode()).decode()

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + (
        expires_delta or timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    )
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)

def decode_access_token(token: str) -> Optional[dict]:
    try:
        return jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
    except JWTError:
        return None
