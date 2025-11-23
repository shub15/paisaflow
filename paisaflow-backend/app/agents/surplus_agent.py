"""
Surplus detection agent.
Identifies surplus income and provides investment recommendations.
Enhanced with Reserve Service integration for smart allocation.
"""
from typing import Dict, Optional
from datetime import datetime, timedelta
from sqlalchemy import select, func

from .base_agent import BaseAgent
from ..models.user import User
from ..models.transaction import Transaction, TransactionType
from ..models.prediction import Prediction
from ..models.notification import NotificationType, NotificationPriority
from ..services.reserve_service import ReserveService
from ..services.budget_tier_service import BudgetTierService
from ..config import get_settings

settings = get_settings()


class SurplusAgent(BaseAgent):
    """Agent for detecting surplus income and suggesting optimal allocation"""
    
    async def analyze(self, user: User) -> Optional[Dict]:
        """
        Analyze if user has surplus income.
        
        Enhanced checks:
        1. Current income vs P90 prediction (best case)
        2. Budget tier status (surplus tier detection)
        3. Reserve fund completion status
        4. Savings rate analysis
        5. Smart allocation recommendations
        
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
        
        # Get budget tier status
        budget_tier_service = BudgetTierService(self.db)
        tier_status = await budget_tier_service.get_current_tier_status(user.id)
        
        # Get reserve status and recommendations
        reserve_service = ReserveService(self.db)
        reserve_status = await reserve_service.get_reserve_status(user.id)
        
        # Calculate surplus
        savings = current_income - current_expenses
        savings_rate = (savings / current_income * 100) if current_income > 0 else 0
        
        # Check if income exceeds P90 (surplus budget) or in surplus tier
        surplus_threshold = prediction.p90_income
        current_tier = tier_status.get('current_tier', 'survival')
        
        # Detect surplus if:
        # 1. Income > P90, OR
        # 2. Currently in surplus tier, OR
        # 3. Savings rate > threshold
        surplus_detected = (
            current_income > surplus_threshold or
            current_tier == 'surplus' or
            savings_rate > settings.SURPLUS_THRESHOLD_PERCENTAGE
        )
        
        if surplus_detected and savings > 0:
            # Get smart allocation recommendations
            allocation_recs = await reserve_service.recommend_allocation(
                user.id,
                savings
            )
            
            # Calculate reserve completion
            reserve_completion = reserve_status['completion_percentage']
            
            # Determine priority message
            if reserve_completion < 25:
                priority_message = "Focus on building emergency reserves first"
            elif reserve_completion < 50:
                priority_message = "Continue building your financial safety net"
            elif reserve_completion < 75:
                priority_message = "You're making great progress on reserves!"
            elif reserve_completion < 100:
                priority_message = "Almost there! Complete your reserves"
            else:
                priority_message = "Reserves complete! Time to invest and grow"
            
            return {
                'notification_type': NotificationType.SURPLUS_ALERT,
                'priority': NotificationPriority.MEDIUM,
                'title': '🎉 Surplus Income Detected!',
                'current_income': current_income,
                'current_expenses': current_expenses,
                'surplus_amount': savings,
                'savings_rate': savings_rate,
                'current_tier': current_tier,
                'p90_income': surplus_threshold,
                'reserve_completion': reserve_completion,
                'priority_message': priority_message,
                'reserve_status': reserve_status,
                'allocation_recommendations': allocation_recs,
                'action_data': {
                    'surplus_amount': savings,
                    'recommended_allocations': allocation_recs['recommendations'],
                    'priority_layer': allocation_recs['priority_layer'],
                    'rationale': allocation_recs['rationale']
                }
            }
        
        return None
    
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
        current_tier = analysis['current_tier']
        reserve_completion = analysis['reserve_completion']
        allocations = analysis['allocation_recommendations']['recommendations']
        rationale = analysis['action_data']['rationale']
        
        # Tier emoji
        tier_emoji = {
            'survival': '🟡',
            'comfortable': '🟢',
            'surplus': '🌟'
        }
        emoji = tier_emoji.get(current_tier, '🟢')
        
        message = f"""
🎉 Congratulations! You have Surplus Income! {emoji}

📊 Your Performance:
• Income: ₹{analysis['current_income']:.2f}
• Expenses: ₹{analysis['current_expenses']:.2f}
• Surplus: ₹{surplus:.2f}
• Savings Rate: {savings_rate:.1f}%
• Current Tier: {current_tier.title()}

💰 Reserve Status:
• Completion: {reserve_completion:.1f}%
• {analysis['priority_message']}

🎯 Smart Allocation Plan:
{rationale}
"""
        
        # Add specific allocation recommendations
        if allocations:
            message += "\n\n💡 Recommended Distribution:\n"
            for layer, amount in allocations.items():
                if amount > 0:
                    layer_name = layer.replace('_', ' ').title()
                    message += f"\n• {layer_name}: ₹{amount:.2f}"
        
        # Add tier-specific advice
        if reserve_completion < 100:
            message += "\n\n✅ Priority: Complete your emergency reserves for financial security."
        else:
            message += "\n\n🚀 Your reserves are complete! Consider:"
            message += "\n• Mutual Fund SIPs for long-term growth"
            message += "\n• Skill development courses"
            message += "\n• Income-generating investments"
        
        message += "\n\n💡 Tip: Automate your savings to build wealth consistently!"
        
        return message.strip()
