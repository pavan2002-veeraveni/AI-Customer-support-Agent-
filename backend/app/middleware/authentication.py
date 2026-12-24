"""JWT authentication and role-based access control dependencies."""
from __future__ import annotations

from typing import Callable

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.database.models import Customer, User
from app.utils.security_utils import decode_access_token

ROLE_MODULES: dict[str, list[str]] = {
    "admin": [
        "dashboard",
        "chat",
        "tickets",
        "knowledge",
        "refunds",
        "escalations",
        "analytics",
        "evaluation",
        "audit_logs",
        "settings",
    ],
    "agent": [
        "dashboard",
        "chat",
        "tickets",
        "knowledge",
        "refunds",
        "escalations",
        "analytics",
        "evaluation",
        "audit_logs",
        "settings",
    ],
    "customer": [
        "dashboard",
        "chat",
        "tickets",
        "knowledge",
        "refunds",
    ],
}

DEMO_CUSTOMER_EMAIL_MAP: dict[str, str] = {
    "customer@cloudpulse.example": "CUST-001",
    "user@test.example": "CUST-T1",
}


def get_scoped_customer(db: Session, user: User) -> Customer | None:
    """Resolve the Customer record bound to a `customer`-role user.

    Returns None for `admin`/`agent` (unrestricted staff scope).
    """
    if user.role in ("admin", "agent"):
        return None
    mapped_code = DEMO_CUSTOMER_EMAIL_MAP.get(user.email.lower())
    if mapped_code:
        cust = db.query(Customer).filter(Customer.customer_code == mapped_code).first()
        if cust:
            return cust
    # Fallback for newly registered customer accounts: bind deterministically to a personal customer code
    personal_code = f"USER-CUST-{user.id:04d}"
    cust = db.query(Customer).filter(Customer.customer_code == personal_code).first()
    if not cust:
        cust = Customer(
            customer_code=personal_code,
            name=user.full_name,
            email_masked="[EMAIL]",
            tier="standard",
        )
        db.add(cust)
        db.flush()
    return cust

bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if not credentials or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication token required",
            headers={"WWW-Authenticate": "Bearer"},
        )
    try:
        payload = decode_access_token(credentials.credentials)
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid authentication token")

    user_id = payload.get("uid")
    if not user_id:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token payload")

    user = db.get(User, int(user_id))
    if not user or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found or inactive")
    return user


def require_roles(*allowed_roles: str) -> Callable[..., User]:
    def _checker(user: User = Depends(get_current_user)) -> User:
        if user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Insufficient permissions. Required role: {', '.join(allowed_roles)}",
            )
        return user

    return _checker
