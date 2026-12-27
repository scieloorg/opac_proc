#!/opt/venv/bin/python
"""Start an RQ worker or scheduler using the existing container entry points."""
import os
import socket
import subprocess
import sys
from pathlib import Path
from uuid import uuid4

redis_url = "redis://{}:{}/0".format(os.environ["OPAC_PROC_REDIS_HOST"],
                                      os.environ["OPAC_PROC_REDIS_PORT"])
os.environ.update(REDIS_URL=redis_url, WORKER_PATH="/app/")
catalog_queues = ["qxml_catalog", "qpdf_catalog"]


def start_worker():
    mode = os.environ.get("OPAC_PROC_WORKER_MODE") or "all"
    if mode == "catalog":
        queues = catalog_queues
    elif mode == "all":
        stages = ["ss", "ex", "tr", "lo"]
        entities = ["collections", "journals", "issues", "articles", "press_releases", "news"]
        queues = [f"q{stage}_{entity}" for stage in stages for entity in entities] + catalog_queues
    else:
        sys.exit(f"Modo de worker invalido: {mode}")
    name = f"{socket.gethostname()}-{uuid4()}"
    os.environ["WORKER_NAME"] = name
    os.execlp("rq", "rq", "worker", f"--url={redis_url}", "--path=/app/",
              f"--name={name}", "--sentry-dsn=" + os.getenv("OPAC_PROC_SENTRY_DSN", ""), *queues)


def start_scheduler():
    mode = os.environ.get("OPAC_PROC_SCHEDULER_MODE") or "catalog"
    if mode == "catalog":
        command = ["-m", "opac_proc.core.catalog_schedule"]
    elif mode == "all":
        command = ["/app/opac_proc/manage.py", "clear_and_setup_all_schedulers"]
    else:
        sys.exit(f"Modo de agendamento invalido: {mode}")
    subprocess.run([sys.executable, *command], check=True)
    os.execlp("rqscheduler", "rqscheduler", f"--url={redis_url}", "--path=/app/",
              "--interval=2", "--verbose")


if __name__ == "__main__":
    if Path(sys.argv[0]).name == "start_worker.sh":
        start_worker()
    else:
        start_scheduler()
