"""
Budget Tier model for tracking user's spending tier based on income predictions.
Supports three tiers: Survival, Comfortable, and Surplus.
"""
from sqlalchemy import Column, Integer, Float, DateTime, ForeignKey, String, Boolean, JSON
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from ..database import Base
import enum


class BudgetTierEnum(str, enum.Enum):
    SURVIVAL = "survival"
    COMFORTABLE = "comfortable"
    SURPLUS = "surplus"


class BudgetTier(Base):
    __tablename__ = "budget_tiers"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    
    # Time Period
    month = Column(Integer, nullable=False)  # 1-12
    year = Column(Integer, nullable=False)
    
    # Budget Tier Thresholds (from prediction)
    survival_budget = Column(Float, nullable=False)  # Based on P10 income
    comfortable_budget = Column(Float, nullable=False)  # Based on P50 income
    surplus_budget = Column(Float, nullable=False)  # Based on P90 income
    
    # Current Status
    current_tier = Column(String, default=BudgetTierEnum.SURVIVAL.value)
    month_to_date_income = Column(Float, default=0.0)
    month_to_date_expenses = Column(Float, default=0.0)
    net_income = Column(Float, default=0.0)
    
    # Recommendations
    recommended_spending_limit = Column(Float)
    recommended_daily_limit = Column(Float)
    days_remaining_in_month = Column(Integer)
    
    # Tier Transition Tracking
    tier_changed_at = Column(DateTime(timezone=True))
    previous_tier = Column(String)
    tier_change_count = Column(Integer, default=0)
    
    # Predictions
    predicted_end_of_month_tier = Column(String)
    days_until_tier_change = Column(Integer)
    probability_of_surplus = Column(Float, default=0.0)  # 0-1
    
    # Alerts
    is_at_risk = Column(Boolean, default=False)
    risk_level = Column(String)  # "low", "medium", "high"
    alert_message = Column(String)
    
    # Metadata
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Additional Data (JSON)
    category_breakdown = Column(JSON, default={})  # Spending by category
    tier_history = Column(JSON, default=[])  # Daily tier tracking
    
    # Relationships
    user = relationship("User", back_populates="budget_tiers")
    
    def determine_current_tier(self) -> str:
        """
        Determine current budget tier based on month-to-date income.
        
        Returns:
            Tier name: "survival", "comfortable", or "surplus"
        """
        if self.month_to_date_income >= self.surplus_budget:
            return BudgetTierEnum.SURPLUS.value
        elif self.month_to_date_income >= self.comfortable_budget:
            return BudgetTierEnum.COMFORTABLE.value
        else:
            return BudgetTierEnum.SURVIVAL.value
    
    def calculate_spending_limit(self, days_remaining: int) -> float:
        """
        Calculate recommended spending limit based on current tier.
        
        Args:
            days_remaining: Days remaining in the month
            
        Returns:
            Recommended spending limit
        """
        current_tier = self.determine_current_tier()
        
        # Calculate available budget based on tier
        if current_tier == BudgetTierEnum.SURPLUS.value:
            available_budget = self.month_to_date_income - self.comfortable_budget
        elif current_tier == BudgetTierEnum.COMFORTABLE.value:
            available_budget = self.month_to_date_income - self.survival_budget
        else:
            available_budget = self.month_to_date_income * 0.8  # Conservative for survival
        
        # Subtract already spent amount
        remaining_budget = available_budget - self.month_to_date_expenses
        
        # Distribute over remaining days
        if days_remaining > 0:
            daily_limit = max(0, remaining_budget / days_remaining)
        else:
            daily_limit = 0
        
        return remaining_budget, daily_limit
    
    def check_expense_impact(self, expense_amount: float) -> dict:
        """
        Check impact of a potential expense on budget tier.
        
        Args:
            expense_amount: Amount of the potential expense
            
        Returns:
            Dict with impact analysis
        """
        current_tier = self.determine_current_tier()
        new_expenses = self.month_to_date_expenses + expense_amount
        available_income = self.month_to_date_income - new_expenses
        
        # Determine tier after expense
        if available_income >= (self.surplus_budget - self.month_to_date_income):
            new_tier = BudgetTierEnum.SURPLUS.value
        elif available_income >= (self.comfortable_budget - self.month_to_date_income):
            new_tier = BudgetTierEnum.COMFORTABLE.value
        else:
            new_tier = BudgetTierEnum.SURVIVAL.value
        
        tier_will_change = current_tier != new_tier
        
        # Calculate impact percentage
        impact_percentage = (expense_amount / self.month_to_date_income * 100) if self.month_to_date_income > 0 else 0
        
        # Determine if expense is affordable
        is_affordable = new_expenses <= (self.month_to_date_income * 0.9)  # Leave 10% buffer
        
        return {
            'current_tier': current_tier,
            'tier_after_expense': new_tier,
            'tier_will_change': tier_will_change,
            'is_affordable': is_affordable,
            'impact_percentage': impact_percentage,
            'remaining_budget': self.month_to_date_income - new_expenses,
            'message': self._generate_impact_message(
                current_tier, new_tier, is_affordable, impact_percentage
            )
        }
    
    def _generate_impact_message(
        self,
        current_tier: str,
        new_tier: str,
        is_affordable: bool,
        impact_percentage: float
    ) -> str:
        """Generate human-readable impact message"""
        if not is_affordable:
            return f"⚠️ This expense exceeds your safe spending limit. Consider postponing if possible."
        
        if current_tier != new_tier:
            return f"📊 This expense will move you from {current_tier} to {new_tier} tier."
        
        if impact_percentage > 20:
            return f"💡 This is a significant expense ({impact_percentage:.1f}% of income). Make sure it's necessary."
        
        return f"✅ This expense is within your {current_tier} budget."
    
    def update_tier_history(self):
        """Add current tier to daily history"""
        from datetime import datetime
        
        if not isinstance(self.tier_history, list):
            self.tier_history = []
        
        self.tier_history.append({
            'date': datetime.now().isoformat(),
            'tier': self.current_tier,
            'income': self.month_to_date_income,
            'expenses': self.month_to_date_expenses
        })
