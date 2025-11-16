# app/__init__.py

# Version of the app package
__version__ = "0.1.0"

# Import key components for easier access (optional to avoid import chains in scripts)
try:
    from .main import app as main_app
    __all__ = ["main_app"]
except ImportError:
    # This can happen when running scripts that don't need the full app
    __all__ = []
