from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.models.user import Role


# Corps de POST /auth/register : inscription libre (on devient "user", jamais technicien/admin).
class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=1, max_length=255)


# Corps de PATCH /users/{id} : réservé à l'administrateur (changer un rôle, désactiver un compte).
class UserUpdate(BaseModel):
    role: Role | None = None
    is_active: bool | None = None

    # Champs facultatifs mais jamais explicitement null (colonnes NOT NULL).
    @field_validator("role", "is_active")
    @classmethod
    def not_null(cls, value):
        if value is None:
            raise ValueError("ce champ ne peut pas être null")
        return value


# Réponse renvoyée au client (sans mot de passe).
class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: EmailStr
    full_name: str
    role: Role
    is_active: bool
    created_at: datetime
