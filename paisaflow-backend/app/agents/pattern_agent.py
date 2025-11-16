"""
Pattern detection agent.
Identifies spending patterns and behavioral insights.
"""
from typing import Dict, Optional
from datetime import datetime, timedelta
from sqlalchemy import select, func
from collections import Counter

from .base_agent import BaseAgent
from ..models.user import User
from ..models.transaction import Transaction, TransactionType, TransactionCategory
from ..models.notification import NotificationType, NotificationPriority


class PatternAgent(BaseAgent):
    """Agent for detecting spending patterns and providing insights"""
    
    async def analyze(self, user: User) -> Optional[Dict]:
        """
        Analyze user's spending patterns.
        
        Detects:
        1. Unusual spending spikes
        2. Category-wise trends
        3. Timing patterns
        
        Args:
            user: User object
        
        Returns:
            Analysis dict if patterns detected, None otherwise
        """
        # Get last 60 days of transactions
        cutoff_date = datetime.now() - timedelta(days=60)
        
        result = await self.db.execute(
            select(Transaction)
            .where(Transaction.user_id == user.id)
            .where(Transaction.transaction_type == TransactionType.EXPENSE)
            .where(Transaction.transaction_date >= cutoff_date)
            .order_by(Transaction.transaction_date)
        )
        transactions = result.scalars().all()
        
        if len(transactions) < 10:
            return None  # Need minimum data
        
        # Analyze category spending
        category_totals = Counter()
        for trans in transactions:
            category_totals[trans.category.value] += trans.amount
        
        # Get top spending category
        top_category, top_amount = category_totals.most_common(1)[0]
        
        # Calculate total expenses
        total_expenses = sum(category_totals.values())
        top_category_percentage = (top_amount / total_expenses * 100) if total_expenses > 0 else 0
        
        # Detect if one category is dominating (>40% of expenses)
        if top_category_percentage > 40:
            # Analyze recent vs older spending in that category
            recent_cutoff = datetime.now() - timedelta(days=14)
            
            recent_spending = sum(
                t.amount for t in transactions
                if t.category.value == top_category and t.transaction_date >= recent_cutoff
            )
            
            older_spending = sum(
                t.amount for t in transactions
                if t.category.value == top_category and t.transaction_date < recent_cutoff
            )
            
            # Normalize by days
            recent_daily_avg = recent_spending / 14
            older_daily_avg = older_spending / 46 if older_spending > 0 else 0
            
            # Check for spike (>50% increase)
            if older_daily_avg > 0 and recent_daily_avg > older_daily_avg * 1.5:
                spike_percentage = ((recent_daily_avg - older_daily_avg) / older_daily_avg) * 100
                
                return {
                    'notification_type': NotificationType.PATTERN_INSIGHT,
                    'priority': NotificationPriority.MEDIUM,
                    'title': f'📊 Spending Pattern Alert: {top_category.replace("_", " ").title()}',
                    'pattern_type': 'spending_spike',
                    'category': top_category,
                    'category_percentage': top_category_percentage,
                    'recent_daily_avg': recent_daily_avg,
                    'older_daily_avg': older_daily_avg,
                    'spike_percentage': spike_percentage,
                    'total_category_spending': top_amount,
                    'action_data': {
                        'category': top_category,
                        'reduce_by': recent_daily_avg - older_daily_avg
                    }
                }
        
        return None
    
    async def generate_recommendation(self, analysis: Dict) -> str:
        """
        Generate personalized pattern insight message.
        
        Args:
            analysis: Analysis result
        
        Returns:
            Formatted message
        """
        category = analysis['category'].replace('_', ' ').title()
        spike = analysis['spike_percentage']
        category_pct = analysis['category_percentage']
        total_spent = analysis['total_category_spending']
        
        message = f"""
We've noticed an unusual pattern in your spending habits.

📈 Pattern Detected:
• Category: {category}
• Makes up {category_pct:.1f}% of your total expenses
• Recent spending increased by {spike:.1f}%
• Total spent (last 60 days): ₹{total_spent:.2f}

Daily Average:
• Recent (last 2 weeks): ₹{analysis['recent_daily_avg']:.2f}
• Previous period: ₹{analysis['older_daily_avg']:.2f}

💡 Suggestions:
1. Review your {category.lower()} expenses
2. Look for alternatives or better deals
3. Set a daily/weekly budget for this category
4. Track closely for the next 2 weeks

Would you like tips to reduce spending in this category?
        """.strip()
        
        return message
