"""
Transaction service for income and expense management.
"""
from typing import List, Optional, Dict
from datetime import datetime, timedelta
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_
from fastapi import HTTPException, status

from ..models.transaction import Transaction, TransactionType
from ..schemas.transaction import TransactionCreate, TransactionUpdate, TransactionSummary


class TransactionService:
    """Service for transaction operations"""
    
    @staticmethod
    def create_transaction_sync(
        transaction_data: dict,
        user_id: int,
        db
    ) -> Transaction:
        """
        Create a new transaction (Synchronous for Celery).
        
        Args:
            transaction_data: Transaction data dict
            user_id: User ID
            db: Database session (Sync)
        
        Returns:
            Created Transaction
        """
        # Convert dict to model if needed, or use as is if it matches
        # Here assuming transaction_data is a dict from the parser
        
        transaction = Transaction(
            user_id=user_id,
            amount=transaction_data.get("amount"),
            transaction_type=transaction_data.get("transaction_type"),
            category=transaction_data.get("category"),
            description=transaction_data.get("description") or transaction_data.get("merchant"),
            transaction_date=datetime.fromisoformat(transaction_data.get("date")) if transaction_data.get("date") else datetime.now(),
            payment_method=transaction_data.get("payment_method", "manual"),
            is_recurring=False,
            source="sms",
            is_validated=True
        )
        
        db.add(transaction)
        db.commit()
        db.refresh(transaction)
        
        # Update user's cached income stats (Sync version would be needed, or skip for now)
        # TransactionService._update_user_income_stats_sync(user_id, db)
        
        return transaction

    @staticmethod
    async def create_transaction(
        transaction_data: TransactionCreate,
        user_id: int,
        db: AsyncSession
    ) -> Transaction:
        """
        Create a new transaction.
        
        Args:
            transaction_data: Transaction data
            user_id: User ID
            db: Database session
        
        Returns:
            Created Transaction
        """
        transaction = Transaction(
            user_id=user_id,
            amount=transaction_data.amount,
            transaction_type=transaction_data.transaction_type,
            category=transaction_data.category,
            description=transaction_data.description,
            transaction_date=transaction_data.transaction_date,
            payment_method=transaction_data.payment_method,
            is_recurring=transaction_data.is_recurring,
            source="manual",
            is_validated=True
        )
        
        db.add(transaction)
        await db.commit()
        await db.refresh(transaction)
        
        # Update user's cached income stats
        await TransactionService._update_user_income_stats(user_id, db)
        
        return transaction
    
    @staticmethod
    async def get_transactions(
        user_id: int,
        db: AsyncSession,
        transaction_type: Optional[TransactionType] = None,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        limit: int = 100,
        offset: int = 0
    ) -> List[Transaction]:
        """
        Get user's transactions with filters.
        
        Args:
            user_id: User ID
            db: Database session
            transaction_type: Filter by type
            start_date: Start date filter
            end_date: End date filter
            limit: Number of results
            offset: Pagination offset
        
        Returns:
            List of transactions
        """
        query = select(Transaction).where(Transaction.user_id == user_id)
        
        if transaction_type:
            query = query.where(Transaction.transaction_type == transaction_type)
        
        if start_date:
            query = query.where(Transaction.transaction_date >= start_date)
        
        if end_date:
            query = query.where(Transaction.transaction_date <= end_date)
        
        query = query.order_by(Transaction.transaction_date.desc()).limit(limit).offset(offset)
        
        result = await db.execute(query)
        return result.scalars().all()
    
    @staticmethod
    async def update_transaction(
        transaction_id: int,
        transaction_update: TransactionUpdate,
        user_id: int,
        db: AsyncSession
    ) -> Transaction:
        """
        Update existing transaction.
        
        Args:
            transaction_id: Transaction ID
            transaction_update: Update data
            user_id: User ID (for authorization)
            db: Database session
        
        Returns:
            Updated Transaction
        """
        result = await db.execute(
            select(Transaction)
            .where(Transaction.id == transaction_id)
            .where(Transaction.user_id == user_id)
        )
        transaction = result.scalar_one_or_none()
        
        if not transaction:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Transaction not found"
            )
        
        # Update fields
        update_data = transaction_update.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(transaction, field, value)
        
        await db.commit()
        await db.refresh(transaction)
        
        return transaction
    
    @staticmethod
    async def delete_transaction(
        transaction_id: int,
        user_id: int,
        db: AsyncSession
    ):
        """
        Delete a transaction.
        
        Args:
            transaction_id: Transaction ID
            user_id: User ID (for authorization)
            db: Database session
        """
        result = await db.execute(
            select(Transaction)
            .where(Transaction.id == transaction_id)
            .where(Transaction.user_id == user_id)
        )
        transaction = result.scalar_one_or_none()
        
        if not transaction:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Transaction not found"
            )
        
        await db.delete(transaction)
        await db.commit()
    
    @staticmethod
    async def get_transaction_summary(
        user_id: int,
        db: AsyncSession,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None
    ) -> TransactionSummary:
        """
        Get transaction summary statistics.
        
        Args:
            user_id: User ID
            db: Database session
            start_date: Start date
            end_date: End date
        
        Returns:
            TransactionSummary with aggregated data
        """
        if not start_date:
            start_date = datetime.now() - timedelta(days=30)
        if not end_date:
            end_date = datetime.now()
        
        # Get income total
        income_result = await db.execute(
            select(func.sum(Transaction.amount), func.count(Transaction.id))
            .where(Transaction.user_id == user_id)
            .where(Transaction.transaction_type == TransactionType.INCOME)
            .where(and_(
                Transaction.transaction_date >= start_date,
                Transaction.transaction_date <= end_date
            ))
        )
        income_data = income_result.one()
        total_income = income_data[0] or 0.0
        income_count = income_data[1] or 0
        
        # Get expense total
        expense_result = await db.execute(
            select(func.sum(Transaction.amount), func.count(Transaction.id))
            .where(Transaction.user_id == user_id)
            .where(Transaction.transaction_type == TransactionType.EXPENSE)
            .where(and_(
                Transaction.transaction_date >= start_date,
                Transaction.transaction_date <= end_date
            ))
        )
        expense_data = expense_result.one()
        total_expenses = expense_data[0] or 0.0
        expense_count = expense_data[1] or 0
        
        days_diff = (end_date - start_date).days or 1
        
        return TransactionSummary(
            total_income=total_income,
            total_expenses=total_expenses,
            net_savings=total_income - total_expenses,
            transaction_count=income_count + expense_count,
            avg_daily_income=total_income / days_diff,
            avg_daily_expense=total_expenses / days_diff,
            period_start=start_date,
            period_end=end_date
        )
    
    @staticmethod
    async def _update_user_income_stats(user_id: int, db: AsyncSession):
        """
        Update cached income statistics for user.
        
        Args:
            user_id: User ID
            db: Database session
        """
        from ..models.user import User
        
        # Calculate average monthly income (last 6 months)
        six_months_ago = datetime.now() - timedelta(days=180)
        
        result = await db.execute(
            select(func.avg(Transaction.amount), func.stddev(Transaction.amount))
            .where(Transaction.user_id == user_id)
            .where(Transaction.transaction_type == TransactionType.INCOME)
            .where(Transaction.transaction_date >= six_months_ago)
        )
        stats = result.one()
        
        avg_income = stats[0] or 0.0
        std_income = stats[1] or 0.0
        
        # Calculate volatility score (0-100)
        volatility = (std_income / (avg_income + 1e-8)) * 100 if avg_income > 0 else 0
        volatility_score = min(volatility, 100)
        
        # Update user
        user_result = await db.execute(select(User).where(User.id == user_id))
        user = user_result.scalar_one()
        user.avg_monthly_income = avg_income
        user.income_volatility_score = volatility_score
        
        await db.commit()
