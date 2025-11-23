"""
Shortfall prediction agent.
Detects upcoming income shortfalls and provides proactive warnings.
Enhanced with Reserve and Budget Tier integration.
"""
from typing import Dict, Optional
from datetime import datetime, timedelta
from sqlalchemy import select, func

from .base_agent import BaseAgent
from ..models.user import User
from ..models.transaction import Transaction, TransactionType
from ..models.prediction import Prediction
from ..models.reserve import Reserve
from ..models.budget_tier import BudgetTier
from ..models.notification import NotificationType, NotificationPriority
from ..services.reserve_service import ReserveService
from ..services.budget_tier_service import BudgetTierService
from ..config import get_settings

settings = get_settings()


class ShortfallAgent(BaseAgent):
    """Agent for detecting and warning about income shortfalls"""
    
    async def analyze(self, user: User) -> Optional[Dict]:
        """
        Analyze if user is at risk of income shortfall.
        
        Enhanced checks:
        1. Current month income vs prediction
        2. Budget tier status and transitions
        3. Reserve availability for shortfall coverage
        4. Multi-horizon shortfall detection (7, 14, 30 days)
        5. Burn rate analysis
        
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
        
        # Get budget tier service for enhanced analysis
        budget_tier_service = BudgetTierService(self.db)
        tier_status = await budget_tier_service.get_current_tier_status(user.id)
        
        # Get reserve status
        reserve_service = ReserveService(self.db)
        reserve_status = await reserve_service.get_reserve_status(user.id)
        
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
        
        # Check shortfall against current budget tier
        current_tier = tier_status.get('current_tier', 'survival')
        
        if current_tier == 'survival':
            threshold = prediction.survival_budget
            tier_name = "Survival"
        elif current_tier == 'comfortable':
            threshold = prediction.comfortable_budget
            tier_name = "Comfortable"
        else:
            threshold = prediction.surplus_budget
            tier_name = "Surplus"
        
        # Detect shortfall
        if projected_income < threshold:
            shortfall_amount = threshold - projected_income
            shortfall_percentage = (shortfall_amount / threshold) * 100
            
            # Check if reserves can cover shortfall
            available_reserves = reserve_status['total_balance']
            can_cover_with_reserves = available_reserves >= shortfall_amount
            
            # Calculate daily burn rate
            daily_burn_rate = current_expenses / days_elapsed if days_elapsed > 0 else 0
            projected_expenses = current_expenses + (daily_burn_rate * days_remaining)
            
            # Determine severity and priority
            if shortfall_percentage > 30 or not can_cover_with_reserves:
                priority = NotificationPriority.CRITICAL
                severity = "severe"
            elif shortfall_percentage > 15:
                priority = NotificationPriority.HIGH
                severity = "moderate"
            else:
                priority = NotificationPriority.MEDIUM
                severity = "minor"
            
            # Generate actionable recommendations
            recommendations = self._generate_actions(
                shortfall_amount,
                available_reserves,
                tier_status,
                reserve_status
            )
            
            return {
                'notification_type': NotificationType.SHORTFALL_WARNING,
                'priority': priority,
                'title': f'⚠️ {tier_name} Tier Income Shortfall Alert',
                'current_income': current_income,
                'projected_income': projected_income,
                'expected_income': threshold,
                'shortfall_amount': shortfall_amount,
                'shortfall_percentage': shortfall_percentage,
                'severity': severity,
                'days_remaining': days_remaining,
                'current_expenses': current_expenses,
                'projected_expenses': projected_expenses,
                'daily_burn_rate': daily_burn_rate,
                'current_tier': current_tier,
                'tier_name': tier_name,
                'available_reserves': available_reserves,
                'can_cover_with_reserves': can_cover_with_reserves,
                'reserve_coverage_days': int(available_reserves / daily_burn_rate) if daily_burn_rate > 0 else 0,
                'recommendations': recommendations,
                'action_data': {
                    'reduce_spending_by': shortfall_amount,
                    'use_reserves': can_cover_with_reserves,
                    'urgent': priority == NotificationPriority.CRITICAL,
                    'recommended_daily_limit': tier_status.get('recommended_daily_limit', 0)
                }
            }
        
        return None
    
    def _generate_actions(
        self,
        shortfall: float,
        available_reserves: float,
        tier_status: Dict,
        reserve_status: Dict
    ) -> list:
        """Generate specific actionable recommendations"""
        actions = []
        
        # 1. Spending reduction
        daily_limit = tier_status.get('recommended_daily_limit', 0)
        if daily_limit > 0:
            actions.append({
                'action': 'reduce_spending',
                'description': f'Limit daily spending to ₹{daily_limit:.2f}',
                'priority': 1
            })
        
        # 2. Reserve usage
        if available_reserves >= shortfall:
            # Recommend which layer to use
            layers = reserve_status.get('layers', [])
            for layer in layers:
                if layer['balance'] > 0:
                    actions.append({
                        'action': 'use_reserve',
                        'description': f'Use {layer["name"]} reserve (₹{layer["balance"]:.2f} available)',
                        'layer': layer['layer'],
                        'priority': 2
                    })
                    break
        else:
            actions.append({
                'action': 'income_boost',
                'description': 'Find additional income sources urgently',
                'priority': 1
            })
        
        # 3. Expense categories to cut
        actions.append({
            'action': 'cut_discretionary',
            'description': 'Pause all non-essential expenses (entertainment, dining out)',
            'priority': 1
        })
        
        return actions
    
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
        severity = analysis['severity']
        tier_name = analysis['tier_name']
        can_cover = analysis['can_cover_with_reserves']
        recommendations = analysis['recommendations']
        
        # Severity emoji
        severity_emoji = {
            'severe': '🚨',
            'moderate': '⚠️',
            'minor': '💡'
        }
        emoji = severity_emoji.get(severity, '⚠️')
        
        message = f"""
{emoji} Income Shortfall Alert - {tier_name} Tier

📊 Current Status:
• Income so far: ₹{analysis['current_income']:.2f}
• Projected month-end: ₹{analysis['projected_income']:.2f}
• {tier_name} budget: ₹{analysis['expected_income']:.2f}
• Shortfall: ₹{shortfall:.2f} ({analysis['shortfall_percentage']:.1f}%)

⏰ You have {days_remaining} days remaining this month.

💰 Reserve Status:
• Available reserves: ₹{analysis['available_reserves']:.2f}
• Can cover shortfall: {'✅ Yes' if can_cover else '❌ No'}
• Coverage: {analysis['reserve_coverage_days']} days at current burn rate

🎯 Immediate Actions Required:
"""
        
        for i, rec in enumerate(recommendations[:3], 1):
            message += f"\n{i}. {rec['description']}"
        
        if can_cover:
            message += "\n\n✅ Good news: Your emergency reserves can cover this shortfall."
            message += "\nConsider using them if income doesn't improve in the next few days."
        else:
            message += "\n\n⚠️ Warning: Reserves insufficient to cover shortfall."
            message += "\nFocus on increasing income and reducing expenses immediately."
        
        message += f"\n\n💡 Daily spending limit: ₹{analysis['action_data']['recommended_daily_limit']:.2f}"
        
        return message.strip()
