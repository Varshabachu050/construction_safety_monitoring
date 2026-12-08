"""Gunicorn settings for Render.  Start command: gunicorn app:app -c gunicorn.conf.py

IMPORTANT: keep workers = 1.
Video/image analysis runs on a background thread with an in-memory queue inside
the web process, and the YOLO + PyTorch models are loaded into that process.
Several worker processes would each get their own queue and their own copy of
the models (several times the RAM). Concurrency comes from threads instead.
Do not add max_requests: restarting the worker would kill a running analysis.
"""
import os

bind = f"0.0.0.0:{os.getenv('PORT', '10000')}"   # Render provides PORT
workers = 1
worker_class = "gthread"
threads = int(os.getenv("WEB_THREADS", "4"))
timeout = int(os.getenv("GUNICORN_TIMEOUT", "300"))   # slow uploads, first model load
graceful_timeout = 30
keepalive = 5
accesslog = "-"
errorlog = "-"
loglevel = os.getenv("LOG_LEVEL", "info")
if os.path.isdir("/dev/shm"):
    worker_tmp_dir = "/dev/shm"
