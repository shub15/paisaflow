"""
SMS parsing API endpoints.
Handles SMS-based transaction extraction.
"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel
from typing import List

from ..database import get_db
from ..schemas.transaction import TransactionResponse
from ..services.sms_service import SMSParserService
from ..services.transaction_service import TransactionService
from ..utils.security import get_current_active_user
from ..models.user import User
from loguru import logger

router = APIRouter(prefix="/sms", tags=["SMS Parser"])


class SMSInput(BaseModel):
    """Schema for SMS input"""
    sms_text: str


class BulkSMSInput(BaseModel):
    """Schema for bulk SMS input"""
    sms_messages: List[str]


@router.post("/parse", response_model=dict)
async def parse_single_sms(
    sms_input: SMSInput,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Parse a single SMS message and extract transaction.
    
    Automatically detects transaction type (income/expense),
    amount, date, and categorizes the transaction.
    
    Returns the parsed transaction and saves it to database.
    """
    sms_service = SMSParserService()
    
    # Validate SMS
    if not sms_service.validate_sms(sms_input.sms_text):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="SMS does not appear to be a valid transaction message"
        )
    
    # Parse SMS
    transaction = sms_service.parse_sms(sms_input.sms_text)
    
    if not transaction:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Could not parse transaction from SMS"
        )
    
    # Save to database
    try:
        saved_transaction = await TransactionService.create_transaction(
            transaction, current_user.id, db
        )
        
        return {
            "message": "SMS parsed successfully",
            "transaction": TransactionResponse.model_validate(saved_transaction)
        }
    
    except Exception as e:
        logger.error(f"Failed to save SMS transaction: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to save transaction"
        )


@router.post("/parse-bulk", response_model=dict)
async def parse_bulk_sms(
    bulk_input: BulkSMSInput,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Parse multiple SMS messages in bulk.
    
    Useful for processing SMS backup or forwarding multiple
    transaction messages at once.
    
    Returns list of successfully parsed transactions.
    """
    sms_service = SMSParserService()
    
    # Parse all SMS
    transactions = sms_service.parse_bulk_sms(bulk_input.sms_messages)
    
    if not transactions:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Could not parse any transactions from provided SMS messages"
        )
    
    # Save to database
    saved_transactions = []
    errors = []
    
    for trans in transactions:
        try:
            saved = await TransactionService.create_transaction(
                trans, current_user.id, db
            )
            saved_transactions.append(saved)
        except Exception as e:
            errors.append(str(e))
            logger.warning(f"Failed to save transaction: {str(e)}")
    
    return {
        "message": "Bulk SMS parsing completed",
        "total_sms": len(bulk_input.sms_messages),
        "transactions_parsed": len(transactions),
        "transactions_saved": len(saved_transactions),
        "errors": len(errors),
        "transactions": [
            TransactionResponse.model_validate(t) for t in saved_transactions
        ]
    }


@router.post("/validate", response_model=dict)
async def validate_sms(sms_input: SMSInput):
    """
    Validate if an SMS message is a transaction message.
    
    Does not save to database, only checks if SMS can be parsed.
    """
    sms_service = SMSParserService()
    
    is_valid = sms_service.validate_sms(sms_input.sms_text)
    
    if is_valid:
        transaction = sms_service.parse_sms(sms_input.sms_text)
        
        return {
            "valid": True,
            "message": "Valid transaction SMS",
            "preview": {
                "amount": transaction.amount if transaction else None,
                "type": transaction.transaction_type.value if transaction else None,
                "category": transaction.category.value if transaction else None
            }
        }
    
    return {
        "valid": False,
        "message": "Not a valid transaction SMS"
    }
