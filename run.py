"""Start backend + frontend with one command: python run.py"""
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PORT = os.getenv("PORT", "8501")
ADDRESS = os.getenv("BIND_ADDRESS", "127.0.0.1")

backend = subprocess.Popen(
    [sys.executable, "-m", "uvicorn", "backend.main:app", "--host", "127.0.0.1", "--port", "8000"],
    cwd=ROOT)
frontend = None
try:
    for _ in range(120):
        if backend.poll() is not None:
            sys.exit("Backend stopped. Read the error above (is PostgreSQL running?).")
        try:
            urllib.request.urlopen("http://127.0.0.1:8000/health", timeout=2)
            break
        except OSError:
            time.sleep(1)
    else:
        sys.exit("Backend did not start in time.")
    frontend = subprocess.Popen(
        [sys.executable, "-m", "streamlit", "run", "frontend/app.py",
         f"--server.port={PORT}", f"--server.address={ADDRESS}"], cwd=ROOT)
    while backend.poll() is None and frontend.poll() is None:
        time.sleep(1)
except KeyboardInterrupt:
    pass
finally:
    for process in (backend, frontend):
        if process and process.poll() is None:
            process.terminate()
