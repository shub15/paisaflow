"""
Reserve model for tracking four-layer emergency fund system.
Stores user's reserve balances and targets for financial stability.
"""
from sqlalchemy import Column, Integer, Float, DateTime, ForeignKey, String, JSON
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from ..database import Base


class Reserve(Base):
    __tablename__ = "reserves"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True, unique=True)
    
    # Current Balances (Four Layers)
    immediate_access_balance = Column(Float, default=0.0)  # Layer 1: 1 week survival
    short_term_buffer_balance = Column(Float, default=0.0)  # Layer 2: 3 weeks survival
    stability_fund_balance = Column(Float, default=0.0)  # Layer 3: 2-3 months comfortable
    opportunity_fund_balance = Column(Float, default=0.0)  # Layer 4: Skill development
    
    # Target Amounts (Calculated from predictions)
    immediate_access_target = Column(Float, default=0.0)
    short_term_buffer_target = Column(Float, default=0.0)
    stability_fund_target = Column(Float, default=0.0)
    opportunity_fund_target = Column(Float, default=0.0)
    
    # Metadata
    total_balance = Column(Float, default=0.0)
    total_target = Column(Float, default=0.0)
    completion_percentage = Column(Float, default=0.0)  # 0-100
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    last_allocation_date = Column(DateTime(timezone=True))
    last_withdrawal_date = Column(DateTime(timezone=True))
    
    # Configuration (JSON)
    allocation_strategy = Column(JSON, default={})  # User preferences for auto-allocation
    
    # Relationships
    user = relationship("User", back_populates="reserve")
    transactions = relationship("ReserveTransaction", back_populates="reserve", cascade="all, delete-orphan")
    
    def calculate_totals(self):
        """Calculate total balance and target"""
        self.total_balance = (
            self.immediate_access_balance +
            self.short_term_buffer_balance +
            self.stability_fund_balance +
            self.opportunity_fund_balance
        )
        
        self.total_target = (
            self.immediate_access_target +
            self.short_term_buffer_target +
            self.stability_fund_target +
            self.opportunity_fund_target
        )
        
        if self.total_target > 0:
            self.completion_percentage = (self.total_balance / self.total_target) * 100
        else:
            self.completion_percentage = 0
    
    def get_layer_status(self, layer: str) -> dict:
        """Get status of a specific reserve layer"""
        layer_map = {
            'immediate_access': {
                'balance': self.immediate_access_balance,
                'target': self.immediate_access_target,
                'name': 'Immediate Access',
                'description': '1 week of survival expenses'
            },
            'short_term_buffer': {
                'balance': self.short_term_buffer_balance,
                'target': self.short_term_buffer_target,
                'name': 'Short-Term Buffer',
                'description': '3 weeks of survival expenses'
            },
            'stability_fund': {
                'balance': self.stability_fund_balance,
                'target': self.stability_fund_target,
                'name': 'Stability Fund',
                'description': '2-3 months of comfortable expenses'
            },
            'opportunity_fund': {
                'balance': self.opportunity_fund_balance,
                'target': self.opportunity_fund_target,
                'name': 'Opportunity Fund',
                'description': 'Skill development and growth'
            }
        }
        
        if layer not in layer_map:
            raise ValueError(f"Invalid layer: {layer}")
        
        layer_info = layer_map[layer]
        balance = layer_info['balance']
        target = layer_info['target']
        
        return {
            'layer': layer,
            'name': layer_info['name'],
            'description': layer_info['description'],
            'balance': balance,
            'target': target,
            'completion_percentage': (balance / target * 100) if target > 0 else 0,
            'is_complete': balance >= target if target > 0 else False
        }


class ReserveTransaction(Base):
    """Track individual reserve allocations and withdrawals"""
    __tablename__ = "reserve_transactions"
    
    id = Column(Integer, primary_key=True, index=True)
    reserve_id = Column(Integer, ForeignKey("reserves.id"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    
    # Transaction Details
    transaction_type = Column(String, nullable=False)  # "allocation" or "withdrawal"
    layer = Column(String, nullable=False)  # "immediate_access", "short_term_buffer", etc.
    amount = Column(Float, nullable=False)
    
    # Reason/Note
    reason = Column(String)
    note = Column(String)
    
    # Balance After Transaction
    balance_after = Column(Float)
    
    # Timestamps
    transaction_date = Column(DateTime(timezone=True), server_default=func.now())
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # Relationships
    reserve = relationship("Reserve", back_populates="transactions")
    user = relationship("User")
