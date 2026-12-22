from pathlib import Path
import secrets, subprocess, os

path = Path(".env.compose")
if not path.exists():
    path.write_text(
        "".join(
            f"{key}={secrets.token_urlsafe(40)}\n"
            for key in ("SECRET_KEY", "PGPASSWORD", "POSTGRES_PASSWORD")
        )
    )
args = ["docker", "compose"]
if Path(".env").exists():
    args += ["--env-file", ".env"]
subprocess.run(args + ["--env-file", str(path), "up", "--build", "-d"], check=True)
