# Dépendances partagées : session, utilisateur connecté, contrôle des rôles.
# (Même construction que dans le projet congés : voir ses commentaires pour plus de détails.)

from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.core.security import decode_access_token
from app.db.session import get_db
from app.models import Role, User

# Lit le token dans l'en-tête "Authorization: Bearer <token>".
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")

# Alias réutilisables.
SessionDep = Annotated[Session, Depends(get_db)]
TokenDep = Annotated[str, Depends(oauth2_scheme)]


# Utilisateur connecté à partir du token, ou 401.
def get_current_user(db: SessionDep, token: TokenDep) -> User:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Identifiants invalides ou token expiré",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        user_id = int(decode_access_token(token)["sub"])
    except (jwt.InvalidTokenError, KeyError, ValueError):
        raise credentials_exception
    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise credentials_exception
    return user


# "current_user: CurrentUser" = il faut être connecté.
CurrentUser = Annotated[User, Depends(get_current_user)]


# Fabrique de dépendances : require_roles(Role.ADMIN) => "il faut être admin" (sinon 403).
def require_roles(*roles: Role):
    def role_checker(current_user: CurrentUser) -> User:
        if current_user.role not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Action non autorisée pour votre rôle",
            )
        return current_user

    return role_checker


# "Staff" = l'équipe support : techniciens et administrateurs.
StaffUser = Annotated[User, Depends(require_roles(Role.TECHNICIAN, Role.ADMIN))]
