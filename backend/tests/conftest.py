
import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy.engine import make_url

backend_env = Path(__file__).resolve().parents[1] / ".env"
load_dotenv(backend_env, override=True)

database_url = os.getenv("DATABASE_URL")

if not database_url:
    raise RuntimeError("DATABASE_URL is missing from backend/.env")

original_url = make_url(database_url)

if original_url.get_backend_name() != "postgresql":
    raise RuntimeError("Tests require PostgreSQL.")

test_url = original_url.set(database="reposentry_test")

# Preserve the actual password and correctly escape URL characters.
os.environ["DATABASE_URL"] = test_url.render_as_string(
    hide_password=False
)
