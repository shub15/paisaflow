"""
Surplus detection agent.
Identifies surplus income and provides investment recommendations.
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


class SurplusAgent(BaseAgent):
    """Agent for detecting surplus income and suggesting investments"""
    
    async def analyze(self, user: User) -> Optional[Dict]:
        """
        Analyze if user has surplus income.
        
        Checks:
        1. Current income vs P90 prediction (best case)
        2. Expenses vs income ratio
        3. Reserve fund completion status
        
        Args:
            user: User object
        
        Returns:
            Analysis dict if surplus detected, None otherwise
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
        
        # Check if income exceeds P90 (surplus budget)
        surplus_threshold = prediction.p90_income
        
        # Also check savings rate
        savings = current_income - current_expenses
        savings_rate = (savings / current_income * 100) if current_income > 0 else 0
        
        # Detect surplus if:
        # 1. Income > P90, OR
        # 2. Savings rate > threshold
        surplus_detected = (
            current_income > surplus_threshold or
            savings_rate > settings.SURPLUS_THRESHOLD_PERCENTAGE
        )
        
        if surplus_detected and savings > 0:
            return {
                'notification_type': NotificationType.SURPLUS_ALERT,
                'priority': NotificationPriority.MEDIUM,
                'title': '🎉 Great News! You have Surplus Income',
                'current_income': current_income,
                'current_expenses': current_expenses,
                'surplus_amount': savings,
                'savings_rate': savings_rate,
                'p90_income': surplus_threshold,
                'reserve_targets': {
                    'immediate_access': prediction.immediate_access_target,
                    'short_term_buffer': prediction.short_term_buffer_target,
                    'stability_fund': prediction.stability_fund_target,
                    'opportunity_fund': prediction.opportunity_fund_target
                },
                'action_data': {
                    'surplus_amount': savings,
                    'allocation_suggestions': self._suggest_allocation(savings, prediction)
                }
            }
        
        return None
    
    def _suggest_allocation(self, surplus: float, prediction: Prediction) -> Dict:
        """
        Suggest how to allocate surplus funds.
        
        Args:
            surplus: Surplus amount
            prediction: User's prediction
        
        Returns:
            Allocation suggestions
        """
        # Simple allocation strategy
        allocations = {
            'emergency_fund': surplus * 0.4,  # 40% to emergency reserves
            'investment': surplus * 0.35,     # 35% to investments
            'opportunity_fund': surplus * 0.15,  # 15% to skill development
            'discretionary': surplus * 0.10   # 10% for personal goals
        }
        
        return allocations
    
    async def generate_recommendation(self, analysis: Dict) -> str:
        """
        Generate personalized surplus recommendation message.
        
        Args:
            analysis: Analysis result
        
        Returns:
            Formatted message
        """
        surplus = analysis['surplus_amount']
        savings_rate = analysis['savings_rate']
        allocations = analysis['action_data']['allocation_suggestions']
        
        message = f"""
Congratulations! You're doing better than expected this month! 🎉

📊 Your Performance:
• Income: ₹{analysis['current_income']:.2f}
• Expenses: ₹{analysis['current_expenses']:.2f}
• Surplus: ₹{surplus:.2f}
• Savings Rate: {savings_rate:.1f}%

💰 Smart Ways to Use Your Surplus:

1. Emergency Fund (₹{allocations['emergency_fund']:.2f})
   Build your financial safety net

2. Investments (₹{allocations['investment']:.2f})
   • Mutual Funds (SIP)
   • Fixed Deposits
   • Digital Gold

3. Opportunity Fund (₹{allocations['opportunity_fund']:.2f})
   Invest in your skills and growth

4. Personal Goals (₹{allocations['discretionary']:.2f})
   Treat yourself responsibly!

Would you like personalized investment recommendations based on your risk profile?
        """.strip()
        
        return message
