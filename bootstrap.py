import os
import subprocess
import sys
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()
load_dotenv(".env.local")

# Use Render's supplied PostgreSQL credentials.
required = ["PGHOST", "PGDATABASE", "PGUSER", "PGPASSWORD"]

missing = [key for key in required if not os.environ.get(key)]
if missing:
    raise RuntimeError(
        "Missing database environment variables: " + ", ".join(missing)
    )

# Apply Django database migrations.
subprocess.run(
    [sys.executable, "manage.py", "migrate"],
    env=os.environ.copy(),
    check=True,
)
