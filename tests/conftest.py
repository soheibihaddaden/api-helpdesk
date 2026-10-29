# Fixtures partagées par tous les tests (PyTest charge ce fichier automatiquement).
# Même principe que dans les projets précédents : un VRAI PostgreSQL, une base de test séparée
# ("helpdesk_db_test") créée automatiquement, et chaque test isolé dans une transaction annulée.
# Pré-requis : docker compose up -d db

import os
from collections.abc import Callable, Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, make_url, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.core.security import create_access_token, hash_password
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models import Role, Ticket, TicketPriority, User

# Base de test : variable TEST_DATABASE_URL, sinon les identifiants de .env.example (port 5435).
TEST_DATABASE_URL = os.getenv(
    "TEST_DATABASE_URL",
    "postgresql+psycopg://helpdesk:helpdesk_password@localhost:5435/helpdesk_db_test",
)


# Crée la base de test si elle n'existe pas (connexion à la base d'administration "postgres").
def create_test_database(url: str) -> None:
    url_obj = make_url(url)
    # AUTOCOMMIT : CREATE DATABASE ne peut pas s'exécuter dans une transaction.
    admin_engine = create_engine(url_obj.set(database="postgres"), isolation_level="AUTOCOMMIT")
    try:
        with admin_engine.connect() as connection:
            exists = connection.scalar(
                text("SELECT 1 FROM pg_database WHERE datname = :name"),
                {"name": url_obj.database},
            )
            if not exists:
                connection.execute(text(f'CREATE DATABASE "{url_obj.database}"'))
    except OperationalError:
        pytest.exit(
            "PostgreSQL est injoignable. Lance d'abord la base avec : docker compose up -d db",
            returncode=1,
        )
    finally:
        admin_engine.dispose()


# Une seule fois pour toute la session : création de la base et des tables.
@pytest.fixture(scope="session")
def engine() -> Generator[Engine, None, None]:
    create_test_database(TEST_DATABASE_URL)
    test_engine = create_engine(TEST_DATABASE_URL)
    Base.metadata.drop_all(bind=test_engine)
    Base.metadata.create_all(bind=test_engine)
    yield test_engine
    test_engine.dispose()


# Pour CHAQUE test : transaction extérieure annulée à la fin.
@pytest.fixture
def db(engine: Engine) -> Generator[Session, None, None]:
    connection = engine.connect()
    transaction = connection.begin()
    session = Session(bind=connection, join_transaction_mode="create_savepoint")
    yield session
    session.close()
    transaction.rollback()
    connection.close()


# Client HTTP de test branché sur la session de test.
@pytest.fixture
def client(db: Session) -> Generator[TestClient, None, None]:
    def override_get_db() -> Generator[Session, None, None]:
        yield db

    app.dependency_overrides[get_db] = override_get_db
    yield TestClient(app)
    app.dependency_overrides.clear()


# Fixture "factory" : crée un utilisateur avec le rôle voulu.
@pytest.fixture
def make_user(db: Session) -> Callable[..., User]:
    def _make_user(email: str, role: Role = Role.USER) -> User:
        user = User(
            email=email,
            full_name=email.split("@")[0].capitalize(),
            hashed_password=hash_password("password123"),
            role=role,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        return user

    return _make_user


# Les personnages des tests.
@pytest.fixture
def admin(make_user) -> User:
    return make_user("admin@test.com", Role.ADMIN)


@pytest.fixture
def tech(make_user) -> User:
    return make_user("tech@test.com", Role.TECHNICIAN)


@pytest.fixture
def tech2(make_user) -> User:
    return make_user("tech2@test.com", Role.TECHNICIAN)


@pytest.fixture
def alice(make_user) -> User:
    return make_user("alice@test.com")


@pytest.fixture
def bob(make_user) -> User:
    return make_user("bob@test.com")


# Fixture "factory" : crée un ticket directement en base (plus rapide que par l'API).
@pytest.fixture
def make_ticket(db: Session) -> Callable[..., Ticket]:
    def _make_ticket(
        creator: User, title: str = "Écran noir", priority: TicketPriority = TicketPriority.MEDIUM
    ) -> Ticket:
        ticket = Ticket(
            title=title, description="Mon écran ne s'allume plus.", priority=priority, creator_id=creator.id
        )
        db.add(ticket)
        db.commit()
        db.refresh(ticket)
        return ticket

    return _make_ticket


# En-têtes HTTP d'un utilisateur authentifié.
def auth(user: User) -> dict[str, str]:
    return {"Authorization": f"Bearer {create_access_token(user.id)}"}
