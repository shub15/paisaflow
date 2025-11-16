"""
Transaction API endpoints.
Handles income and expense tracking operations.
"""
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional, List
from datetime import datetime

from ..database import get_db
from ..schemas.transaction import (
    TransactionCreate,
    TransactionUpdate,
    TransactionResponse,
    TransactionSummary,
    TransactionType
)
from ..services.transaction_service import TransactionService
from ..utils.security import get_current_active_user
from ..models.user import User

router = APIRouter(prefix="/transactions", tags=["Transactions"])


@router.post("", response_model=TransactionResponse, status_code=status.HTTP_201_CREATED)
async def create_transaction(
    transaction: TransactionCreate,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Create a new income or expense transaction.
    
    - **amount**: Transaction amount (must be positive)
    - **transaction_type**: 'income' or 'expense'
    - **category**: Transaction category
    - **transaction_date**: Date of transaction
    """
    result = await TransactionService.create_transaction(
        transaction, current_user.id, db
    )
    return TransactionResponse.model_validate(result)


@router.get("", response_model=List[TransactionResponse])
async def get_transactions(
    transaction_type: Optional[TransactionType] = None,
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Get list of user's transactions with optional filters.
    
    - **transaction_type**: Filter by 'income' or 'expense'
    - **start_date**: Filter transactions from this date
    - **end_date**: Filter transactions until this date
    - **limit**: Maximum number of results (default: 100)
    - **offset**: Pagination offset (default: 0)
    """
    transactions = await TransactionService.get_transactions(
        current_user.id, db, transaction_type, start_date, end_date, limit, offset
    )
    return [TransactionResponse.model_validate(t) for t in transactions]


@router.get("/summary", response_model=TransactionSummary)
async def get_transaction_summary(
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Get aggregated transaction statistics for a period.
    
    Returns total income, expenses, net savings, and daily averages.
    Default period is last 30 days if dates not provided.
    """
    return await TransactionService.get_transaction_summary(
        current_user.id, db, start_date, end_date
    )


@router.get("/{transaction_id}", response_model=TransactionResponse)
async def get_transaction(
    transaction_id: int,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """Get a specific transaction by ID"""
    from sqlalchemy import select
    from ..models.transaction import Transaction
    
    result = await db.execute(
        select(Transaction)
        .where(Transaction.id == transaction_id)
        .where(Transaction.user_id == current_user.id)
    )
    transaction = result.scalar_one_or_none()
    
    if not transaction:
        from fastapi import HTTPException
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Transaction not found"
        )
    
    return TransactionResponse.model_validate(transaction)


@router.put("/{transaction_id}", response_model=TransactionResponse)
async def update_transaction(
    transaction_id: int,
    transaction_update: TransactionUpdate,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Update an existing transaction.
    Only provided fields will be updated.
    """
    result = await TransactionService.update_transaction(
        transaction_id, transaction_update, current_user.id, db
    )
    return TransactionResponse.model_validate(result)


@router.delete("/{transaction_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_transaction(
    transaction_id: int,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Delete a transaction permanently.
    This action cannot be undone.
    """
    await TransactionService.delete_transaction(transaction_id, current_user.id, db)
    return None
