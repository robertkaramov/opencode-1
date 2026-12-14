"""Development entry point.

Production deployments should use a WSGI server, for example:
``gunicorn --workers 1 --threads 8 "app:create_app()"``.
"""

from __future__ import annotations

from app import create_app

app = create_app()


if __name__ == "__main__":
    app.run(
        host=app.config["HOST"],
        port=app.config["PORT"],
        debug=app.config["DEBUG"],
    )
