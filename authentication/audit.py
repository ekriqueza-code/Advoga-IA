from typing import Optional, Dict, Any
from sqlalchemy.orm import Session
from database.models import AuditLog

def log_action(
    db: Session,
    tenant_id: int,
    action: str,
    resource_type: str,
    user_id: Optional[int] = None,
    resource_id: Optional[str] = None,
    details: Optional[Dict[str, Any]] = None,
    ip_address: Optional[str] = None
):
    entry = AuditLog(
        tenant_id=tenant_id,
        user_id=user_id,
        action=action,
        resource_type=resource_type,
        resource_id=str(resource_id) if resource_id is not None else None,
        details=details or {},
        ip_address=ip_address
    )
    db.add(entry)
    db.commit()