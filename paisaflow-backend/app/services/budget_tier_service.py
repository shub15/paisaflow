"""
Budget Tier Service - Manages three-tier budget system.
Handles tier calculations, expense checking, and recommendations.
"""
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, extract
from typing import Optional, Dict, List
from datetime import datetime, timedelta
from calendar import monthrange
from loguru import logger

from ..models.budget_tier import BudgetTier, BudgetTierEnum
from ..models.prediction import Prediction
from ..models.transaction import Transaction, TransactionType
from ..schemas.budget_tier import (
    BudgetTierStatus,
    ExpenseCheck,
    ExpenseCheckResult,
    BudgetTierForecast
)


class BudgetTierService:
    """Service for managing budget tiers"""
    
    def __init__(self, db: AsyncSession):
        self.db = db
    
    async def get_or_create_current_tier(self, user_id: int) -> BudgetTier:
        """
        Get or create budget tier for current month.
        
        Args:
            user_id: User ID
            
        Returns:
            BudgetTier object
        """
        now = datetime.now()
        month = now.month
        year = now.year
        
        result = await self.db.execute(
            select(BudgetTier).where(
                and_(
                    BudgetTier.user_id == user_id,
                    BudgetTier.month == month,
                    BudgetTier.year == year
                )
            )
        )
        budget_tier = result.scalar_one_or_none()
        
        if not budget_tier:
            # Get latest prediction to set budgets
            prediction_result = await self.db.execute(
                select(Prediction)
                .where(Prediction.user_id == user_id)
                .order_by(Prediction.created_at.desc())
                .limit(1)
            )
            prediction = prediction_result.scalar_one_or_none()
            
            if prediction:
                budget_tier = BudgetTier(
                    user_id=user_id,
                    month=month,
                    year=year,
                    survival_budget=prediction.survival_budget,
                    comfortable_budget=prediction.comfortable_budget,
                    surplus_budget=prediction.surplus_budget
                )
            else:
                # Default budgets if no prediction exists
                budget_tier = BudgetTier(
                    user_id=user_id,
                    month=month,
                    year=year,
                    survival_budget=10000.0,
                    comfortable_budget=20000.0,
                    surplus_budget=30000.0
                )
            
            self.db.add(budget_tier)
            await self.db.commit()
            await self.db.refresh(budget_tier)
            logger.info(f"Created budget tier for user {user_id}, {month}/{year}")
        
        return budget_tier
    
    async def update_tier_from_transactions(self, user_id: int) -> BudgetTier:
        """
        Update budget tier based on current month's transactions.
        
        Args:
            user_id: User ID
            
        Returns:
            Updated BudgetTier
        """
        budget_tier = await self.get_or_create_current_tier(user_id)
        now = datetime.now()
        
        # Get month-to-date transactions
        month_start = datetime(now.year, now.month, 1)
        
        # Calculate income
        income_result = await self.db.execute(
            select(Transaction).where(
                and_(
                    Transaction.user_id == user_id,
                    Transaction.transaction_type == TransactionType.INCOME,
                    Transaction.transaction_date >= month_start,
                    Transaction.transaction_date <= now
                )
            )
        )
        income_transactions = income_result.scalars().all()
        total_income = sum(t.amount for t in income_transactions)
        
        # Calculate expenses
        expense_result = await self.db.execute(
            select(Transaction).where(
                and_(
                    Transaction.user_id == user_id,
                    Transaction.transaction_type == TransactionType.EXPENSE,
                    Transaction.transaction_date >= month_start,
                    Transaction.transaction_date <= now
                )
            )
        )
        expense_transactions = expense_result.scalars().all()
        total_expenses = sum(t.amount for t in expense_transactions)
        
        # Update budget tier
        budget_tier.month_to_date_income = total_income
        budget_tier.month_to_date_expenses = total_expenses
        budget_tier.net_income = total_income - total_expenses
        
        # Determine current tier
        old_tier = budget_tier.current_tier
        new_tier = budget_tier.determine_current_tier()
        
        if old_tier != new_tier:
            budget_tier.previous_tier = old_tier
            budget_tier.current_tier = new_tier
            budget_tier.tier_changed_at = datetime.now()
            budget_tier.tier_change_count += 1
            logger.info(f"User {user_id} tier changed from {old_tier} to {new_tier}")
        
        # Calculate spending limits
        days_in_month = monthrange(now.year, now.month)[1]
        days_remaining = days_in_month - now.day
        budget_tier.days_remaining_in_month = days_remaining
        
        if days_remaining > 0:
            remaining_budget, daily_limit = budget_tier.calculate_spending_limit(days_remaining)
            budget_tier.recommended_spending_limit = remaining_budget
            budget_tier.recommended_daily_limit = daily_limit
        
        # Update tier history
        budget_tier.update_tier_history()
        
        await self.db.commit()
        await self.db.refresh(budget_tier)
        
        return budget_tier
    
    async def get_current_tier_status(self, user_id: int) -> Dict:
        """
        Get current month's budget tier status.
        
        Args:
            user_id: User ID
            
        Returns:
            Dict with tier status
        """
        budget_tier = await self.update_tier_from_transactions(user_id)
        
        return {
            'month': budget_tier.month,
            'year': budget_tier.year,
            'current_tier': budget_tier.current_tier,
            'survival_budget': budget_tier.survival_budget,
            'comfortable_budget': budget_tier.comfortable_budget,
            'surplus_budget': budget_tier.surplus_budget,
            'month_to_date_income': budget_tier.month_to_date_income,
            'month_to_date_expenses': budget_tier.month_to_date_expenses,
            'net_income': budget_tier.net_income,
            'recommended_spending_limit': budget_tier.recommended_spending_limit,
            'recommended_daily_limit': budget_tier.recommended_daily_limit,
            'days_remaining_in_month': budget_tier.days_remaining_in_month,
            'tier_change_count': budget_tier.tier_change_count
        }
    
    async def check_expense_impact(
        self,
        user_id: int,
        expense_check: ExpenseCheck
    ) -> ExpenseCheckResult:
        """
        Check impact of a potential expense on budget tier.
        
        Args:
            user_id: User ID
            expense_check: Expense details to check
            
        Returns:
            ExpenseCheckResult with impact analysis
        """
        budget_tier = await self.update_tier_from_transactions(user_id)
        impact = budget_tier.check_expense_impact(expense_check.amount)
        
        return ExpenseCheckResult(**impact)
    
    async def get_tier_forecast(
        self,
        user_id: int,
        months_ahead: int = 3
    ) -> List[BudgetTierForecast]:
        """
        Get forecasted budget tiers for future months.
        
        Args:
            user_id: User ID
            months_ahead: Number of months to forecast
            
        Returns:
            List of forecasted budget tiers
        """
        # Get predictions for future months
        result = await self.db.execute(
            select(Prediction)
            .where(Prediction.user_id == user_id)
            .order_by(Prediction.created_at.desc())
            .limit(months_ahead)
        )
        predictions = result.scalars().all()
        
        forecasts = []
        now = datetime.now()
        
        for i in range(1, months_ahead + 1):
            future_date = now + timedelta(days=30 * i)
            month = future_date.month
            year = future_date.year
            
            # Find matching prediction or use latest
            prediction = next(
                (p for p in predictions if p.prediction_month == month and p.prediction_year == year),
                predictions[0] if predictions else None
            )
            
            if prediction:
                # Determine predicted tier based on P50 income
                if prediction.p50_income >= prediction.surplus_budget:
                    predicted_tier = BudgetTierEnum.SURPLUS.value
                elif prediction.p50_income >= prediction.comfortable_budget:
                    predicted_tier = BudgetTierEnum.COMFORTABLE.value
                else:
                    predicted_tier = BudgetTierEnum.SURVIVAL.value
                
                forecast = BudgetTierForecast(
                    month=month,
                    year=year,
                    predicted_tier=predicted_tier,
                    survival_budget=prediction.survival_budget,
                    comfortable_budget=prediction.comfortable_budget,
                    surplus_budget=prediction.surplus_budget,
                    confidence=prediction.confidence_score if hasattr(prediction, 'confidence_score') else 0.7
                )
                forecasts.append(forecast)
        
        return forecasts
    
    async def calculate_budget_tiers_from_prediction(
        self,
        user_id: int,
        prediction: Prediction
    ) -> BudgetTier:
        """
        Calculate and save budget tiers from income prediction.
        
        Args:
            user_id: User ID
            prediction: Income prediction
            
        Returns:
            Created/updated BudgetTier
        """
        month = prediction.prediction_month
        year = prediction.prediction_year
        
        # Check if budget tier already exists
        result = await self.db.execute(
            select(BudgetTier).where(
                and_(
                    BudgetTier.user_id == user_id,
                    BudgetTier.month == month,
                    BudgetTier.year == year
                )
            )
        )
        budget_tier = result.scalar_one_or_none()
        
        if budget_tier:
            # Update existing
            budget_tier.survival_budget = prediction.survival_budget
            budget_tier.comfortable_budget = prediction.comfortable_budget
            budget_tier.surplus_budget = prediction.surplus_budget
        else:
            # Create new
            budget_tier = BudgetTier(
                user_id=user_id,
                month=month,
                year=year,
                survival_budget=prediction.survival_budget,
                comfortable_budget=prediction.comfortable_budget,
                surplus_budget=prediction.surplus_budget
            )
            self.db.add(budget_tier)
        
        await self.db.commit()
        await self.db.refresh(budget_tier)
        
        logger.info(f"Updated budget tiers for user {user_id}, {month}/{year}")
        
        return budget_tier
    
    async def get_tier_history(
        self,
        user_id: int,
        months_back: int = 6
    ) -> List[Dict]:
        """
        Get historical budget tier performance.
        
        Args:
            user_id: User ID
            months_back: Number of months to retrieve
            
        Returns:
            List of historical tier data
        """
        now = datetime.now()
        start_date = now - timedelta(days=30 * months_back)
        
        result = await self.db.execute(
            select(BudgetTier)
            .where(BudgetTier.user_id == user_id)
            .order_by(BudgetTier.year.desc(), BudgetTier.month.desc())
            .limit(months_back)
        )
        budget_tiers = result.scalars().all()
        
        history = []
        for bt in budget_tiers:
            savings_rate = (bt.net_income / bt.month_to_date_income * 100) if bt.month_to_date_income > 0 else 0
            
            history.append({
                'month': bt.month,
                'year': bt.year,
                'tier': bt.current_tier,
                'total_income': bt.month_to_date_income,
                'total_expenses': bt.month_to_date_expenses,
                'net_income': bt.net_income,
                'savings_rate': savings_rate,
                'tier_changes': bt.tier_change_count
            })
        
        return history
