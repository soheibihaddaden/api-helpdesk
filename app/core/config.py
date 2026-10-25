# Module de configuration : toutes les valeurs réglables de l'application sont réunies ici.
# (Même principe que dans les projets précédents.)

from pydantic_settings import BaseSettings, SettingsConfigDict


# Chaque attribut = un paramètre, lu dans la variable d'environnement du même nom.
class Settings(BaseSettings):
    # Lecture du fichier .env en UTF-8, variables inconnues ignorées (ex. POSTGRES_USER).
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Titre affiché dans la documentation Swagger.
    PROJECT_NAME: str = "API de tickets support (helpdesk)"
    # URL de connexion PostgreSQL (valeur par défaut = développement local, port 5435).
    DATABASE_URL: str = "postgresql+psycopg://helpdesk:helpdesk_password@localhost:5435/helpdesk_db"
    # Clé de signature des JWT (à remplacer en production via .env).
    SECRET_KEY: str = "dev-secret-key-a-remplacer-en-production-0123456789abcdef"
    # Algorithme de signature des JWT.
    ALGORITHM: str = "HS256"
    # Durée de vie d'un token, en minutes.
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    # Administrateur créé au démarrage (None = ne rien créer).
    FIRST_ADMIN_EMAIL: str | None = None
    FIRST_ADMIN_PASSWORD: str | None = None


# Instance unique importée partout : from app.core.config import settings
settings = Settings()
