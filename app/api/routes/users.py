from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select

from app.api.deps import SessionDep, require_roles
from app.models import Role, User
from app.schemas.user import UserRead, UserUpdate

# Toutes les routes de ce fichier sont réservées à l'équipe support (techniciens + admins).
router = APIRouter(
    prefix="/users",
    tags=["Utilisateurs"],
    dependencies=[Depends(require_roles(Role.TECHNICIAN, Role.ADMIN))],
)


# GET /users : liste des comptes (ex. ?role=technician pour choisir à qui assigner un ticket).
@router.get("", response_model=list[UserRead])
def list_users(
    db: SessionDep,
    role: Role | None = None,
    skip: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
):
    query = select(User)
    if role is not None:
        query = query.where(User.role == role)
    query = query.order_by(User.full_name, User.id).offset(skip).limit(limit)
    return db.scalars(query).all()


# PATCH /users/{user_id} : changer le rôle ou désactiver un compte.
# En plus de la règle du routeur, cette route exige spécifiquement le rôle admin :
# un technicien ne peut pas promouvoir quelqu'un.
@router.patch(
    "/{user_id}",
    response_model=UserRead,
    dependencies=[Depends(require_roles(Role.ADMIN))],
)
def update_user(user_id: int, user_in: UserUpdate, db: SessionDep):
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Utilisateur introuvable")
    # Seulement les champs envoyés, puis UPDATE.
    for field, value in user_in.model_dump(exclude_unset=True).items():
        setattr(user, field, value)
    db.commit()
    db.refresh(user)
    return user
