"""
Core package.

Provides configuration, database, security, and dependency helpers.
"""

from .config import Config
from .database import Base, SessionLocal, engine
from .middleware import RequestTimingMiddleware, SecurityHeadersMiddleware
from .security import (
    create_access_token,
    get_password_hash,
    verify_password,
    verify_token,
)

__all__ = [
    # Config
    "Config",
    # Database
    "Base",
    "engine",
    "SessionLocal",
    # Middleware
    "RequestTimingMiddleware",
    "SecurityHeadersMiddleware",
    # Security
    "verify_password",
    "get_password_hash",
    "create_access_token",
    "verify_token",
]
