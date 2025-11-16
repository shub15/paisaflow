"""
OCR API endpoints.
Handles file upload and processing for bank statements.
"""
from fastapi import APIRouter, Depends, UploadFile, File, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List
from loguru import logger

from ..database import get_db
from ..schemas.transaction import TransactionResponse, BulkTransactionUpload, TransactionSource
# Optional import (may not be available in all environments)
try:
    from ..services.ocr_service import OCRService
    _has_ocr_support = True
except ImportError:
    _has_ocr_support = False
    OCRService = None
from ..services.transaction_service import TransactionService
from ..utils.security import get_current_active_user
from ..models.user import User
from ..config import get_settings

settings = get_settings()

router = APIRouter(prefix="/ocr", tags=["OCR"])


@router.post("/upload-statement", response_model=dict)
async def upload_bank_statement(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Upload bank statement (PDF or image) for OCR processing.
    
    Extracts transactions automatically and saves them.
    Supported formats: PDF, JPG, JPEG, PNG
    
    Maximum file size: 10 MB
    """
    # Check if OCR is supported
    if not _has_ocr_support or OCRService is None:
        raise HTTPException(
            status_code=status.HTTP_501_NOT_IMPLEMENTED,
            detail="OCR functionality not available in this environment"
        )
    
    # Validate file type
    allowed_extensions = ['.pdf', '.jpg', '.jpeg', '.png']
    if file.filename is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File name is missing"
        )
    file_ext = '.' + file.filename.split('.')[-1].lower()
    
    if file_ext not in allowed_extensions:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file type. Allowed: {', '.join(allowed_extensions)}"
        )
    
    # Read file content
    file_content = await file.read()
    
    # Check file size
    max_size = settings.UPLOAD_MAX_SIZE_MB * 1024 * 1024  # Convert to bytes
    if len(file_content) > max_size:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"File too large. Maximum size: {settings.UPLOAD_MAX_SIZE_MB} MB"
        )
    
    # Process with OCR
    ocr_service = OCRService()
    
    try:
        user_id = int(str(current_user.id))
        transactions, metadata = await ocr_service.process_bank_statement(
            file_content, file.filename, user_id
        )
        
        # Save transactions to database
        saved_transactions = []
        for trans in transactions:
            try:
                saved = await TransactionService.create_transaction(
                    trans, user_id, db
                )
                saved_transactions.append(saved)
            except Exception as e:
                # Log error but continue with other transactions
                logger.warning(f"Failed to save transaction: {str(e)}")
        
        return {
            "message": "Bank statement processed successfully",
            "transactions_extracted": len(transactions),
            "transactions_saved": len(saved_transactions),
            "metadata": metadata,
            "transactions": [
                TransactionResponse.model_validate(t) for t in saved_transactions
            ]
        }
    
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"OCR processing failed: {str(e)}"
        )
