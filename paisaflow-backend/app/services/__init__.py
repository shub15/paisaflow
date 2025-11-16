# services/__init__.py

"""Business logic services for PaisaFlow application."""

from .auth_service import AuthService
from .transaction_service import TransactionService
from .sms_service import SMSParserService
from .model_service import ModelService
from .recommendation_service import generate_financial_recommendations
from .notification_service import NotificationService

# Optional imports (may not be available in all environments)
try:
    from .ocr_service import OCRService

    _has_ocr_support = True
except ImportError:
    _has_ocr_support = False

if _has_ocr_support:
    __all__ = [
        "AuthService",
        "TransactionService",
        "OCRService",
        "SMSParserService",
        "ModelService",
        "generate_financial_recommendations",
        "NotificationService",
    ]
else:
    __all__ = [
        "AuthService",
        "TransactionService",
        "SMSParserService",
        "ModelService",
        "generate_financial_recommendations",
        "NotificationService",
    ]
