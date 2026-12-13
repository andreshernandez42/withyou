from __future__ import annotations
from typing import Callable
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.security import decode_access_token
from app.models import User


bearer = HTTPBearer(auto_error=False)


def current_user(authorization: HTTPAuthorizationCredentials | None = Depends(bearer), db: Session = Depends(get_db)) -> User:
    if not authorization or authorization.scheme.lower() != "bearer":
        raise HTTPException(status_code=401, detail="Token requerido")
    payload = decode_access_token(authorization.credentials.strip())
    if not payload:
        raise HTTPException(status_code=401, detail="Token inválido o expirado")
    user = db.get(User, payload.get("sub"))
    if not user or user.status != "ACTIVE":
        raise HTTPException(status_code=401, detail="Usuario no disponible")
    return user


def require_roles(*roles: str) -> Callable:
    allowed = {r.upper() for r in roles}
    def dependency(user: User = Depends(current_user)) -> User:
        if user.role.upper() not in allowed:
            raise HTTPException(status_code=403, detail="Rol insuficiente")
        return user
    return dependency
