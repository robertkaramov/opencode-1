"""Flask extension singletons.

They are created without an application and bound later in the factory via
``init_app`` so tests can build isolated application instances.
"""

from __future__ import annotations

from flask_login import LoginManager
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()

login_manager = LoginManager()
login_manager.login_view = "auth.login"
login_manager.login_message = "Для доступа к этой странице необходимо войти."
login_manager.login_message_category = "warning"
