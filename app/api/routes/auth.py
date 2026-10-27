from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select

from app.api.deps import CurrentUser, SessionDep
from app.core.security import create_access_token, hash_password, verify_password
from app.models import User
from app.schemas.token import Token
from app.schemas.user import UserCreate, UserRead

router = APIRouter(prefix="/auth", tags=["Authentification"])


# POST /auth/register : n'importe qui peut créer un compte pour ouvrir des tickets.
@router.post("/register", response_model=UserRead, status_code=status.HTTP_201_CREATED)
def register(user_in: UserCreate, db: SessionDep):
    # E-mail déjà utilisé => 409.
    if db.scalar(select(User).where(User.email == user_in.email)) is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Cet e-mail est déjà utilisé")
    # Le rôle n'est pas choisi par le client : il vaut "user" (valeur par défaut du modèle).
    user = User(
        email=user_in.email,
        full_name=user_in.full_name,
        hashed_password=hash_password(user_in.password),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


# POST /auth/login : e-mail (champ "username") + mot de passe => JWT.
@router.post("/login", response_model=Token)
def login(form_data: Annotated[OAuth2PasswordRequestForm, Depends()], db: SessionDep):
    user = db.scalar(select(User).where(User.email == form_data.username))
    # Même message que l'e-mail soit inconnu ou le mot de passe faux.
    if user is None or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="E-mail ou mot de passe incorrect",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Compte désactivé")
    return Token(access_token=create_access_token(user.id))


# GET /auth/me : profil de l'utilisateur connecté.
@router.get("/me", response_model=UserRead)
def read_me(current_user: CurrentUser):
    return current_user
