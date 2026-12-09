import os

from dotenv import load_dotenv
from sqlalchemy import create_engine, event, MetaData
from sqlalchemy.orm import declarative_base, sessionmaker

load_dotenv()

# Стандартное соглашение об именовании для Alembic/SQLAlchemy
NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}

# Передаем convention в MetaData (создаем Base один раз!)
metadata = MetaData(naming_convention=NAMING_CONVENTION)
Base = declarative_base(metadata=metadata)

SQLALCHEMY_DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "sqlite:///./sql_app.db",
)

if os.getenv("VERCEL") == "1":
    if not os.getenv("DATABASE_URL"):
        raise RuntimeError(
            "DATABASE_URL must be configured for persistent storage on Vercel."
        )
    if SQLALCHEMY_DATABASE_URL.startswith("sqlite"):
        raise RuntimeError(
            "SQLite is not supported for persistent Vercel deployments. "
            "Configure a PostgreSQL DATABASE_URL."
        )

if SQLALCHEMY_DATABASE_URL.startswith(("postgres://", "postgresql://")):
    SQLALCHEMY_DATABASE_URL = SQLALCHEMY_DATABASE_URL.replace(
        "postgres://", "postgresql+psycopg://", 1
    ).replace("postgresql://", "postgresql+psycopg://", 1)

is_sqlite = SQLALCHEMY_DATABASE_URL.startswith("sqlite")

engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    connect_args={"check_same_thread": False} if is_sqlite else {},
    pool_pre_ping=not is_sqlite,
)


# Enable foreign key enforcement for every SQLite connection.
if is_sqlite:

    @event.listens_for(engine, "connect")
    def enable_sqlite_foreign_keys(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
