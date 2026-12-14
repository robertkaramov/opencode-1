"""Platform-specific system metric collectors."""

from app.services.system.factory import create_collector

__all__ = ["create_collector"]
