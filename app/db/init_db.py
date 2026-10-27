from sqlalchemy import select

from app.core.config import settings
from app.core.security import hash_password
from app.db.base import Base
from app.db.session import SessionLocal, engine
# Charge tous les modèles (donc toutes les tables de Base.metadata).
from app.models import Role, User


# Prépare la base au démarrage de l'API.
def init_db() -> None:
    # Crée les tables et les types ENUM PostgreSQL manquants.
    Base.metadata.create_all(bind=engine)

    # Pas d'admin configuré dans .env => rien d'autre à faire.
    if not settings.FIRST_ADMIN_EMAIL or not settings.FIRST_ADMIN_PASSWORD:
        return

    with SessionLocal() as db:
        # On ne crée l'admin que s'il n'existe pas déjà.
        admin = db.scalar(select(User).where(User.email == settings.FIRST_ADMIN_EMAIL))
        if admin is None:
            db.add(
                User(
                    email=settings.FIRST_ADMIN_EMAIL,
                    full_name="Administrateur",
                    hashed_password=hash_password(settings.FIRST_ADMIN_PASSWORD),
                    role=Role.ADMIN,
                )
            )
            db.commit()
