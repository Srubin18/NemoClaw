# Gunicorn config for the ORBIT AI Automation Scan webapp.
# Run: gunicorn webapp:app  (this file is picked up automatically)

bind = "0.0.0.0:8000"

# IMPORTANT: 1 worker process, multiple threads.
# webapp.py keeps the report index (SCANS dict) in process memory. With >1
# worker the /report/<id>.pdf request can land on a worker that never saw the
# scan and 404 ("Report expired") — verified locally with workers=2. Threads
# in a single process share that dict, so the app stays correct while still
# handling concurrent requests. Only raise `workers` after webapp.py falls
# back to checking /tmp/scans on disk for unknown ids.
workers = 1
threads = 8
worker_class = "gthread"

# WeasyPrint can take several seconds on a long report; give it headroom
# before gunicorn kills the worker.
timeout = 120
graceful_timeout = 30
keepalive = 5

# Recycle workers periodically to keep memory in check (WeasyPrint/Pango
# allocations can accumulate). Jitter avoids both workers restarting at once.
max_requests = 200
max_requests_jitter = 50

# Log to stdout/stderr so Docker / Render / Railway capture everything.
accesslog = "-"
errorlog = "-"
loglevel = "info"
