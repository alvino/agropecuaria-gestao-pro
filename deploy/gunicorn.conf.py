
import os


bind = "127.0.0.1:8001"

workers = int(
    os.environ.get("GUNICORN_WORKERS", "2")
)

threads = 2

worker_class = "gthread"

timeout = 120

graceful_timeout = 30

keepalive = 5

max_requests = 1000

max_requests_jitter = 100

accesslog = None

errorlog = "-"

loglevel = "info"

capture_output = True

forwarded_allow_ips = "127.0.0.1"

preload_app = False
