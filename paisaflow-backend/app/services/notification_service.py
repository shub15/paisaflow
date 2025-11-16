"""
Notification service for managing user notifications.
"""
from typing import List, Optional
from datetime import datetime
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_

from ..models.notification import Notification, NotificationType
from ..models.user import User


class NotificationService:
    """Service for notification operations"""
    
    @staticmethod
    async def get_notifications(
        user_id: int,
        db: AsyncSession,
        unread_only: bool = False,
        limit: int = 50
    ) -> List[Notification]:
        """
        Get user notifications.
        
        Args:
            user_id: User ID
            db: Database session
            unread_only: Only return unread notifications
            limit: Maximum number of results
        
        Returns:
            List of notifications
        """
        query = select(Notification).where(Notification.user_id == user_id)
        
        if unread_only:
            query = query.where(Notification.is_read == False)
        
        query = query.order_by(Notification.created_at.desc()).limit(limit)
        
        result = await db.execute(query)
        return result.scalars().all()
    
    @staticmethod
    async def mark_as_read(
        notification_id: int,
        user_id: int,
        db: AsyncSession
    ) -> bool:
        """
        Mark notification as read.
        
        Args:
            notification_id: Notification ID
            user_id: User ID (for authorization)
            db: Database session
        
        Returns:
            True if successful
        """
        result = await db.execute(
            select(Notification)
            .where(and_(
                Notification.id == notification_id,
                Notification.user_id == user_id
            ))
        )
        notification = result.scalar_one_or_none()
        
        if notification:
            notification.is_read = True
            notification.read_at = datetime.now()
            await db.commit()
            return True
        
        return False
    
    @staticmethod
    async def mark_all_as_read(user_id: int, db: AsyncSession) -> int:
        """
        Mark all notifications as read for user.
        
        Args:
            user_id: User ID
            db: Database session
        
        Returns:
            Number of notifications marked as read
        """
        result = await db.execute(
            select(Notification)
            .where(and_(
                Notification.user_id == user_id,
                Notification.is_read == False
            ))
        )
        notifications = result.scalars().all()
        
        count = 0
        for notif in notifications:
            notif.is_read = True
            notif.read_at = datetime.now()
            count += 1
        
        await db.commit()
        return count
