import enum
from datetime import datetime

from sqlalchemy import DateTime, Enum, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


# Les trois rôles du helpdesk.
class Role(str, enum.Enum):
    # Utilisateur : ouvre des tickets et suit les siens.
    USER = "user"
    # Technicien : prend en charge les tickets et les fait avancer.
    TECHNICIAN = "technician"
    # Administrateur : voit tout, assigne les tickets, gère les rôles.
    ADMIN = "admin"


# Table des utilisateurs.
class User(Base):
    __tablename__ = "users"

    # Clé primaire auto-incrémentée.
    id: Mapped[int] = mapped_column(primary_key=True)
    # E-mail unique (identifiant de connexion).
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    # Nom affiché dans les tickets et les commentaires.
    full_name: Mapped[str] = mapped_column(String(255))
    # Empreinte du mot de passe.
    hashed_password: Mapped[str] = mapped_column(String(255))
    # Rôle, stocké dans un type ENUM PostgreSQL ("user" par défaut à l'inscription).
    role: Mapped[Role] = mapped_column(
        Enum(Role, name="user_role", values_callable=lambda e: [m.value for m in e]),
        default=Role.USER,
    )
    # Compte actif ?
    is_active: Mapped[bool] = mapped_column(default=True)
    # Date de création, remplie par PostgreSQL.
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
