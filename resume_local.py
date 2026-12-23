"""Resume the already provisioned Windows workspace, including after a reboot."""

from pathlib import Path
import subprocess, sys, time, socket, os

os.chdir(Path(__file__).resolve().parent)


def start(port, args):
    def ready():
        with socket.socket() as s:
            s.settimeout(0.5)
            return s.connect_ex(("127.0.0.1", port)) == 0

    if ready():
        return
    with open("local-services.log", "ab") as log:
        process = subprocess.Popen(
            args, stdout=log, stderr=log, creationflags=subprocess.CREATE_NO_WINDOW
        )
    for _ in range(120):
        if ready():
            return
        if process.poll() is not None:
            break
        time.sleep(1)
    raise RuntimeError(f"Check local-services.log for port {port}")


if __name__ == "__main__":
    start(
        55439,
        [
            "node_modules/@embedded-postgres/windows-x64/native/bin/postgres.exe",
            "-D",
            ".pgdata",
            "-h",
            "127.0.0.1",
            "-p",
            "55439",
        ],
    )
    clam = Path(".services/clam/clamav-1.5.5.win.x64").resolve()
    start(3310, [str(clam / "clamd.exe"), "--config-file=" + str(clam / "clamd.conf")])
    start(9010, [sys.executable, "media_server.py"])
    start(8025, [sys.executable, "manage.py", "inbound"])
    start(8000, [sys.executable, "serve.py"])
    print("http://localhost:8000/")
