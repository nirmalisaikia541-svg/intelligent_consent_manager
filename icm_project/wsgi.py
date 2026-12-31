"""WSGI config for icm_project (includes Vercel `app` alias and cold-start DB init)."""

import os
from pathlib import Path
from django.core.wsgi import get_wsgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "icm_project.settings")
application = get_wsgi_application()

# On Vercel serverless, /tmp is the only writable directory; initialize SQLite on cold start.
if os.environ.get("VERCEL") and not Path("/tmp/db.sqlite3").exists():
    from django.core.management import call_command

    call_command("migrate", interactive=False, verbosity=0)
    call_command("seed_icm", verbosity=0)

app = application
