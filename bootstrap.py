import secrets, os
from pathlib import Path
from dotenv import load_dotenv
import psycopg
from psycopg import sql
import subprocess, sys

load_dotenv()
local = Path(".pgpw").exists()
if local and not Path(".env.local").exists():
    Path(".env.local").write_text(
        f"LOCAL=1\nPGSSLMODE=disable\nSECRET_KEY={secrets.token_hex(48)}\nPGPASSWORD={secrets.token_hex(32)}\n"
    )
load_dotenv(".env.local")
admin = Path(".pgpw").read_text() if local else os.environ["POSTGRES_PASSWORD"]
config = dict(os.environ, PGUSER="postgres", PGPASSWORD=admin)
with psycopg.connect(
    host=config.get("PGHOST", "127.0.0.1"),
    port=config.get("PGPORT", 55439),
    user="postgres",
    dbname="postgres",
    password=admin,
    sslmode=config.get("PGSSLMODE", "require"),
    autocommit=True,
) as db:
    if not db.execute("SELECT 1 FROM pg_roles WHERE rolname='invoice_app'").fetchone():
        db.execute(
            sql.SQL("CREATE ROLE invoice_app LOGIN PASSWORD {}").format(
                sql.Literal(os.environ["PGPASSWORD"])
            )
        )
subprocess.run([sys.executable, "manage.py", "migrate"], env=config, check=True)
