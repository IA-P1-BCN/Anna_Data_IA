"""Configuración del proyecto leída desde el archivo .env."""

import os
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import quote_plus

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent.parent
QUERIES_DIR = ROOT_DIR / "queries"

load_dotenv(ROOT_DIR / ".env")


@dataclass(frozen=True)
class Settings:
    db_host: str
    db_port: int
    db_user: str
    db_password: str
    db_name: str
    output_dir: Path
    kaggle_dir: Path

    @property
    def database_url(self) -> str:
        password = quote_plus(self.db_password)
        return (
            f"mysql+mysqlconnector://{self.db_user}:{password}"
            f"@{self.db_host}:{self.db_port}/{self.db_name}"
        )


def _resolve(path: str) -> Path:
    p = Path(path)
    return p if p.is_absolute() else ROOT_DIR / p


def get_settings() -> Settings:
    """Lee las variables de entorno y devuelve la configuración."""
    password = os.getenv("DB_PASSWORD")
    if password is None:
        raise RuntimeError(
            "Falta DB_PASSWORD. Copia .env.example como .env y rellena tus credenciales."
        )
    return Settings(
        db_host=os.getenv("DB_HOST", "localhost"),
        db_port=int(os.getenv("DB_PORT", "3306")),
        db_user=os.getenv("DB_USER", "root"),
        db_password=password,
        db_name=os.getenv("DB_NAME", "olist"),
        output_dir=_resolve(os.getenv("OUTPUT_DIR", "output")),
        kaggle_dir=_resolve(os.getenv("KAGGLE_DIR", "kaggle")),
    )
