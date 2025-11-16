"""
Shortfall prediction agent.
Detects upcoming income shortfalls and provides proactive warnings.
"""
from typing import Dict, Optional
from datetime import datetime, timedelta
from sqlalchemy import select, func

from .base_agent import BaseAgent
from ..models.user import User
from ..models.transaction import Transaction, TransactionType
from ..models.prediction import Prediction
from ..models.notification import NotificationType, NotificationPriority
from ..config import get_settings

settings = get_settings()


class ShortfallAgent(BaseAgent):
    """Agent for detecting and warning about income shortfalls"""
    
    async def analyze(self, user: User) -> Optional[Dict]:
        """
        Analyze if user is at risk of income shortfall.
        
        Checks:
        1. Current month income vs prediction
        2. Upcoming expenses vs available funds
        3. Burn rate analysis
        
        Args:
            user: User object
        
        Returns:
            Analysis dict if shortfall detected, None otherwise
        """
        # Get current month data
        now = datetime.now()
        month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        
        # Get current month income
        income_result = await self.db.execute(
            select(func.sum(Transaction.amount))
            .where(Transaction.user_id == user.id)
            .where(Transaction.transaction_type == TransactionType.INCOME)
            .where(Transaction.transaction_date >= month_start)
        )
        current_income = income_result.scalar() or 0.0
        
        # Get current month expenses
        expense_result = await self.db.execute(
            select(func.sum(Transaction.amount))
            .where(Transaction.user_id == user.id)
            .where(Transaction.transaction_type == TransactionType.EXPENSE)
            .where(Transaction.transaction_date >= month_start)
        )
        current_expenses = expense_result.scalar() or 0.0
        
        # Get latest prediction
        pred_result = await self.db.execute(
            select(Prediction)
            .where(Prediction.user_id == user.id)
            .order_by(Prediction.created_at.desc())
            .limit(1)
        )
        prediction = pred_result.scalar_one_or_none()
        
        if not prediction:
            return None
        
        # Calculate days remaining in month
        next_month = (month_start + timedelta(days=32)).replace(day=1)
        days_remaining = (next_month - now).days
        
        # Projected month-end income (linear projection)
        days_elapsed = now.day
        if days_elapsed > 0:
            daily_income_rate = current_income / days_elapsed
            projected_income = current_income + (daily_income_rate * days_remaining)
        else:
            projected_income = current_income
        
        # Check if shortfall is likely
        shortfall_threshold = prediction.p10_income  # Survival budget
        
        if projected_income < shortfall_threshold:
            shortfall_amount = shortfall_threshold - projected_income
            shortfall_percentage = (shortfall_amount / shortfall_threshold) * 100
            
            # Determine priority
            if shortfall_percentage > 30:
                priority = NotificationPriority.CRITICAL
            elif shortfall_percentage > 15:
                priority = NotificationPriority.HIGH
            else:
                priority = NotificationPriority.MEDIUM
            
            return {
                'notification_type': NotificationType.SHORTFALL_WARNING,
                'priority': priority,
                'title': '⚠️ Income Shortfall Alert',
                'current_income': current_income,
                'projected_income': projected_income,
                'expected_income': shortfall_threshold,
                'shortfall_amount': shortfall_amount,
                'days_remaining': days_remaining,
                'current_expenses': current_expenses,
                'action_data': {
                    'reduce_spending_by': shortfall_amount,
                    'urgent': priority == NotificationPriority.CRITICAL
                }
            }
        
        return None
    
    async def generate_recommendation(self, analysis: Dict) -> str:
        """
        Generate personalized shortfall warning message.
        
        Args:
            analysis: Analysis result
        
        Returns:
            Formatted message
        """
        shortfall = analysis['shortfall_amount']
        days_remaining = analysis['days_remaining']
        current_expenses = analysis['current_expenses']
        
        message = f"""
Your income this month is tracking lower than expected.

📊 Current Status:
• Income so far: ₹{analysis['current_income']:.2f}
• Projected month-end: ₹{analysis['projected_income']:.2f}
• Survival budget: ₹{analysis['expected_income']:.2f}
• Shortfall: ₹{shortfall:.2f}

⏰ You have {days_remaining} days remaining this month.

💡 Recommended Actions:
1. Reduce discretionary spending by ₹{shortfall:.2f}
2. Focus on essential expenses only
3. Look for additional income opportunities
4. Use your emergency reserves if needed

Your current expenses are ₹{current_expenses:.2f}. Try to limit spending to essentials.
        """.strip()
        
        return message
