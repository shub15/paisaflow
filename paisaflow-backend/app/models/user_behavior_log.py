"""
User behavior log for tracking interactions and model retraining.
Captures user actions for continuous learning and personalization.
"""
from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Text, JSON
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from ..database import Base


class UserBehaviorLog(Base):
    __tablename__ = "user_behavior_logs"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    
    # Event Information
    event_type = Column(String, nullable=False)  # "login", "transaction_added", "prediction_viewed"
    event_category = Column(String)  # "engagement", "financial_action", "app_usage"
    
    # Event Data
    event_data = Column(JSON)  # Structured event details
    
    # Context
    session_id = Column(String)
    device_info = Column(Text)
    
    # Timestamp
    created_at = Column(DateTime(timezone=True), server_default=func.now(), index=True)
    
    # Relationships
    user = relationship("User", back_populates="behavior_logs")
