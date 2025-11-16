"""
Recommendations API endpoints.
Handles AI-generated recommendations and notifications.
"""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List, Optional
from pydantic import BaseModel

from ..database import get_db
from ..services.notification_service import NotificationService
from ..models.notification import Notification
from ..utils.security import get_current_active_user
from ..models.user import User

router = APIRouter(prefix="/recommendations", tags=["Recommendations"])


class NotificationResponse(BaseModel):
    """Response schema for notifications"""
    id: int
    notification_type: str
    priority: str
    title: str
    message: str
    is_read: bool
    created_at: str
    
    class Config:
        from_attributes = True


@router.get("/notifications", response_model=List[NotificationResponse])
async def get_notifications(
    unread_only: bool = Query(False),
    limit: int = Query(50, ge=1, le=100),
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Get user's notifications and recommendations.
    
    - **unread_only**: Only return unread notifications
    - **limit**: Maximum number of results
    """
    notifications = await NotificationService.get_notifications(
        current_user.id, db, unread_only, limit
    )
    
    return [
        NotificationResponse(
            id=n.id,
            notification_type=n.notification_type.value,
            priority=n.priority.value,
            title=n.title,
            message=n.message,
            is_read=n.is_read,
            created_at=n.created_at.isoformat()
        )
        for n in notifications
    ]


@router.post("/notifications/{notification_id}/read")
async def mark_notification_read(
    notification_id: int,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """Mark a specific notification as read"""
    success = await NotificationService.mark_as_read(
        notification_id, current_user.id, db
    )
    
    if success:
        return {"message": "Notification marked as read"}
    else:
        from fastapi import HTTPException, status
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Notification not found"
        )


@router.post("/notifications/read-all")
async def mark_all_notifications_read(
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """Mark all notifications as read"""
    count = await NotificationService.mark_all_as_read(current_user.id, db)
    
    return {
        "message": f"{count} notifications marked as read",
        "count": count
    }
