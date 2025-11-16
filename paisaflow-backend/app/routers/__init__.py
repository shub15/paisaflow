# routers/__init__.py

"""API routers for PaisaFlow application."""

from .auth import router as auth_router
from .users import router as users_router
from .transactions import router as transactions_router
from .sms_parser import router as sms_parser_router
from .predictions import router as predictions_router
from .recommendations import router as recommendations_router

# Optional imports (may not be available in all environments)
try:
    from .ocr import router as ocr_router

    _has_ocr_support = True
except ImportError:
    _has_ocr_support = False

if _has_ocr_support:
    __all__ = [
        "auth_router",
        "users_router",
        "transactions_router",
        "ocr_router",
        "sms_parser_router",
        "predictions_router",
        "recommendations_router",
    ]
else:
    __all__ = [
        "auth_router",
        "users_router",
        "transactions_router",
        "sms_parser_router",
        "predictions_router",
        "recommendations_router",
    ]
