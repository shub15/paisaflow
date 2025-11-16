"""
Base agent class for proactive financial coaching.
Provides common functionality for all specialized agents.
"""
from abc import ABC, abstractmethod
from typing import Dict, List, Optional
from datetime import datetime
from sqlalchemy.ext.asyncio import AsyncSession
from loguru import logger

from ..models.notification import Notification, NotificationType, NotificationPriority
from ..models.user import User


class BaseAgent(ABC):
    """Abstract base class for financial coaching agents"""
    
    def __init__(self, db: AsyncSession):
        """
        Initialize base agent.
        
        Args:
            db: Database session
        """
        self.db = db
        self.agent_name = self.__class__.__name__
    
    @abstractmethod
    async def analyze(self, user: User) -> Optional[Dict]:
        """
        Analyze user's financial situation.
        
        Args:
            user: User object
        
        Returns:
            Analysis result dictionary or None
        """
        pass
    
    @abstractmethod
    async def generate_recommendation(self, analysis: Dict) -> str:
        """
        Generate recommendation based on analysis.
        
        Args:
            analysis: Analysis result
        
        Returns:
            Recommendation message
        """
        pass
    
    async def trigger(self, user: User) -> bool:
        """
        Main trigger method for agent execution.
        
        Args:
            user: User to analyze
        
        Returns:
            True if notification was sent
        """
        try:
            logger.info(f"{self.agent_name} triggered for user {user.id}")
            
            # Analyze
            analysis = await self.analyze(user)
            
            if not analysis:
                logger.debug(f"{self.agent_name}: No action needed for user {user.id}")
                return False
            
            # Generate recommendation
            recommendation = await self.generate_recommendation(analysis)
            
            # Create notification
            await self.create_notification(
                user_id=user.id,
                notification_type=analysis['notification_type'],
                priority=analysis['priority'],
                title=analysis['title'],
                message=recommendation,
                action_data=analysis.get('action_data')
            )
            
            logger.info(f"{self.agent_name}: Notification sent to user {user.id}")
            return True
        
        except Exception as e:
            logger.error(f"{self.agent_name} error for user {user.id}: {str(e)}")
            return False
    
    async def create_notification(
        self,
        user_id: int,
        notification_type: NotificationType,
        priority: NotificationPriority,
        title: str,
        message: str,
        action_data: Optional[str] = None
    ):
        """
        Create and save notification.
        
        Args:
            user_id: User ID
            notification_type: Type of notification
            priority: Priority level
            title: Notification title
            message: Notification message
            action_data: Optional action data
        """
        notification = Notification(
            user_id=user_id,
            notification_type=notification_type,
            priority=priority,
            title=title,
            message=message,
            action_data=action_data
        )
        
        self.db.add(notification)
        await self.db.commit()
