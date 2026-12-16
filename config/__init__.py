try:
    from .celery import app as celery_app  # noqa: F401
except ImportError:  # Celery is optional; `manage.py run_monitor` works without it
    celery_app = None
