"""
Prediction model for storing LSTM forecasts.
Stores P10/P50/P90 income predictions and budget tiers.
"""
from sqlalchemy import Column, Integer, Float, DateTime, ForeignKey, String, JSON
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from ..database import Base


class Prediction(Base):
    __tablename__ = "predictions"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    
    # Prediction Period
    prediction_month = Column(Integer, nullable=False)  # 1-12
    prediction_year = Column(Integer, nullable=False)
    
    # Income Predictions (Percentiles)
    p10_income = Column(Float, nullable=False)  # Worst case (10th percentile)
    p50_income = Column(Float, nullable=False)  # Median (50th percentile)
    p90_income = Column(Float, nullable=False)  # Best case (90th percentile)
    
    # Budget Tiers (Pre-calculated)
    survival_budget = Column(Float, nullable=False)
    comfortable_budget = Column(Float, nullable=False)
    surplus_budget = Column(Float, nullable=False)
    
    # Reserve Recommendations
    immediate_access_target = Column(Float)  # 1 week
    short_term_buffer_target = Column(Float)  # 3 weeks
    stability_fund_target = Column(Float)  # 2-3 months
    opportunity_fund_target = Column(Float)  # Skill development
    
    # Model Information
    model_version = Column(String)
    confidence_score = Column(Float)  # 0-1
    
    # Additional Metadata
    features_used = Column(JSON)  # List of features used for prediction
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # Relationships
    user = relationship("User", back_populates="predictions")
