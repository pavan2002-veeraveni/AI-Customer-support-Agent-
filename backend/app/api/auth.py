"""Authentication API endpoints: login, register, me."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.database.models import User
from app.database.schemas import LoginRequest, RegisterRequest, TokenResponse, UserOut
from app.middleware.authentication import ROLE_MODULES, get_current_user, get_scoped_customer
from app.services.audit import write_audit_event
from app.utils.security_utils import create_access_token, hash_password, verify_password

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    user = db.query(User).filter(User.email == email).first()
    if not user or not user.is_active or not verify_password(payload.password, user.password_hash):
        write_audit_event(
            "auth_login_failed",
            "auth",
            {"role": "unknown"},
            db=db,
            entity_type="user",
            actor_type="system",
            outcome="denied",
        )
        db.commit()
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")

    token = create_access_token(subject=user.email, role=user.role, user_id=user.id)
    write_audit_event(
        "auth_login_success",
        f"USER-{user.id}",
        {"role": user.role},
        db=db,
        entity_type="user",
        actor_user_id=user.id,
        actor_type="user",
        outcome="ok",
    )
    db.commit()
    return TokenResponse(access_token=token, user=UserOut.model_validate(user))


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    if "@" not in email or "." not in email.split("@")[-1]:
        raise HTTPException(status_code=400, detail="Valid email address required")
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(status_code=409, detail="Email is already registered")

    # Never allow self-registration as admin
    safe_role = payload.role if payload.role in ("customer", "agent") else "customer"
    user = User(
        email=email,
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        role=safe_role,
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    token = create_access_token(subject=user.email, role=user.role, user_id=user.id)
    write_audit_event(
        "auth_register",
        f"USER-{user.id}",
        {"role": safe_role},
        db=db,
        entity_type="user",
        actor_user_id=user.id,
        actor_type="user",
        outcome="ok",
    )
    db.commit()
    return TokenResponse(access_token=token, user=UserOut.model_validate(user))


@router.get("/me", response_model=UserOut)
def me(current_user: User = Depends(get_current_user)):
    return UserOut.model_validate(current_user)


@router.get("/permissions")
def my_permissions(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    cust = get_scoped_customer(db, current_user)
    return {
        "role": current_user.role,
        "modules": ROLE_MODULES.get(current_user.role, ROLE_MODULES["customer"]),
        "customer_code": cust.customer_code if cust else None,
        "customer_name": cust.name if cust else None,
        "can_manage_tickets": current_user.role in ("admin", "agent"),
        "can_approve_refunds": current_user.role in ("admin", "agent"),
        "can_delete_kb": current_user.role == "admin",
        "can_edit_kb": current_user.role in ("admin", "agent"),
        "can_run_evaluation": current_user.role in ("admin", "agent"),
        "can_view_audit_logs": current_user.role in ("admin", "agent"),
    }
