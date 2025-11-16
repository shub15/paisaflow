"""
User management API endpoints.
Handles user profile operations and preferences.
"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from ..database import get_db
from ..schemas.user import UserResponse, UserUpdate, UserProfile
from ..models.user import User
from ..models.transaction import Transaction
from ..utils.security import get_current_active_user

router = APIRouter(prefix="/users", tags=["Users"])


@router.get("/profile", response_model=UserProfile)
async def get_user_profile(
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Get detailed profile of current user including financial summary.
    """
    # Get transaction statistics
    income_result = await db.execute(
        select(func.count(Transaction.id), func.sum(Transaction.amount))
        .where(Transaction.user_id == current_user.id)
        .where(Transaction.transaction_type == "income")
    )
    income_data = income_result.one()
    
    expense_result = await db.execute(
        select(func.sum(Transaction.amount))
        .where(Transaction.user_id == current_user.id)
        .where(Transaction.transaction_type == "expense")
    )
    expense_data = expense_result.scalar()
    
    total_transactions = income_data[0] or 0
    total_income = income_data[1] or 0.0
    total_expenses = expense_data or 0.0
    
    return UserProfile(
        id=current_user.id,
        email=current_user.email,
        full_name=current_user.full_name,
        phone=current_user.phone,
        occupation=current_user.occupation,
        subscription_tier=current_user.subscription_tier,
        avg_monthly_income=current_user.avg_monthly_income,
        income_volatility_score=current_user.income_volatility_score,
        total_transactions=total_transactions,
        total_income=total_income,
        total_expenses=total_expenses,
        created_at=current_user.created_at
    )


@router.put("/profile", response_model=UserResponse)
async def update_user_profile(
    user_update: UserUpdate,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Update current user's profile information.
    Only provided fields will be updated.
    """
    update_data = user_update.model_dump(exclude_unset=True)
    
    for field, value in update_data.items():
        if field == "preferences":
            # Handle preferences separately (JSON field)
            current_user.preferences = value.model_dump() if value else {}
        else:
            setattr(current_user, field, value)
    
    await db.commit()
    await db.refresh(current_user)
    
    return UserResponse.model_validate(current_user)


@router.delete("/profile", status_code=status.HTTP_204_NO_CONTENT)
async def delete_user_account(
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Delete current user's account permanently.
    This action cannot be undone and will delete all associated data.
    """
    await db.delete(current_user)
    await db.commit()
    
    return None


@router.post("/onboarding/complete")
async def complete_onboarding(
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Mark user onboarding as completed.
    Called after user completes initial setup wizard.
    """
    current_user.onboarding_completed = True
    await db.commit()
    
    return {
        "message": "Onboarding completed successfully",
        "onboarding_completed": True
    }
