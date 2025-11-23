"""
Reserve API Router - Endpoints for four-layer emergency fund management.
Handles reserve status, allocations, withdrawals, and recommendations.
"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List, Optional

from ..database import get_db
from ..models.user import User
from ..services.reserve_service import ReserveService
from ..schemas.reserve import (
    ReserveStatus,
    ReserveLayerStatus,
    ReserveAllocation,
    ReserveWithdrawal,
    ReserveTransactionResponse,
    ReserveRecommendation
)
from ..utils.security import get_current_active_user

router = APIRouter(prefix="/reserves", tags=["Reserves"])


@router.get("/status", response_model=dict)
async def get_reserve_status(
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Get current reserve status for the authenticated user.
    
    Returns complete reserve information including:
    - Total balance and target
    - Completion percentage
    - Status of all four layers
    - Last allocation and withdrawal dates
    
    **Layers**:
    - Immediate Access: 1 week of survival expenses
    - Short-Term Buffer: 3 weeks of survival expenses
    - Stability Fund: 2-3 months of comfortable expenses
    - Opportunity Fund: Skill development and growth
    """
    try:
        service = ReserveService(db)
        status = await service.get_reserve_status(current_user.id)
        return status
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve reserve status: {str(e)}"
        )


@router.get("/layer/{layer_name}", response_model=ReserveLayerStatus)
async def get_layer_status(
    layer_name: str,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Get status of a specific reserve layer.
    
    **Valid layer names**:
    - immediate_access
    - short_term_buffer
    - stability_fund
    - opportunity_fund
    """
    valid_layers = ['immediate_access', 'short_term_buffer', 'stability_fund', 'opportunity_fund']
    
    if layer_name not in valid_layers:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid layer name. Must be one of: {', '.join(valid_layers)}"
        )
    
    try:
        service = ReserveService(db)
        reserve = await service.get_or_create_reserve(current_user.id)
        layer_status = reserve.get_layer_status(layer_name)
        return layer_status
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve layer status: {str(e)}"
        )


@router.post("/allocate", response_model=dict)
async def allocate_to_reserve(
    allocation: ReserveAllocation,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Allocate funds to a reserve layer.
    
    **Request Body**:
    - layer: Layer name (immediate_access, short_term_buffer, stability_fund, opportunity_fund)
    - amount: Amount to allocate (must be positive)
    - note: Optional note about the allocation
    
    **Returns**: Updated reserve status
    
    **Example**:
    ```json
    {
        "layer": "immediate_access",
        "amount": 5000.0,
        "note": "Emergency fund contribution"
    }
    ```
    """
    try:
        service = ReserveService(db)
        result = await service.allocate_to_reserve(current_user.id, allocation)
        return {
            "message": f"Successfully allocated ₹{allocation.amount} to {allocation.layer}",
            "reserve_status": result
        }
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to allocate funds: {str(e)}"
        )


@router.post("/withdraw", response_model=dict)
async def withdraw_from_reserve(
    withdrawal: ReserveWithdrawal,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Withdraw funds from a reserve layer.
    
    **Request Body**:
    - layer: Layer name
    - amount: Amount to withdraw (must be positive)
    - reason: Reason for withdrawal (required)
    - note: Optional additional note
    
    **Returns**: Updated reserve status
    
    **Example**:
    ```json
    {
        "layer": "immediate_access",
        "amount": 2000.0,
        "reason": "Medical emergency",
        "note": "Hospital bill payment"
    }
    ```
    """
    try:
        service = ReserveService(db)
        result = await service.withdraw_from_reserve(current_user.id, withdrawal)
        return {
            "message": f"Successfully withdrew ₹{withdrawal.amount} from {withdrawal.layer}",
            "reserve_status": result
        }
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to withdraw funds: {str(e)}"
        )


@router.get("/history", response_model=List[ReserveTransactionResponse])
async def get_reserve_history(
    layer: Optional[str] = None,
    limit: int = 50,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Get reserve transaction history.
    
    **Query Parameters**:
    - layer: Optional filter by layer name
    - limit: Maximum number of transactions to return (default: 50, max: 100)
    
    **Returns**: List of reserve transactions ordered by date (newest first)
    """
    if limit > 100:
        limit = 100
    
    try:
        service = ReserveService(db)
        transactions = await service.get_transaction_history(
            current_user.id,
            layer=layer,
            limit=limit
        )
        return transactions
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve transaction history: {str(e)}"
        )


@router.get("/recommendations", response_model=ReserveRecommendation)
async def get_allocation_recommendations(
    available_amount: float,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Get smart allocation recommendations for available funds.
    
    Uses priority-based logic to recommend optimal distribution across layers:
    1. Fill Immediate Access to target
    2. Fill Short-Term Buffer to target
    3. Fill Stability Fund to target
    4. Allocate remaining to Opportunity Fund
    
    **Query Parameters**:
    - available_amount: Amount available to allocate
    
    **Returns**: Recommended allocation per layer with rationale
    
    **Example**: `/reserves/recommendations?available_amount=10000`
    """
    if available_amount <= 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Available amount must be positive"
        )
    
    try:
        service = ReserveService(db)
        recommendations = await service.recommend_allocation(
            current_user.id,
            available_amount
        )
        return recommendations
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to generate recommendations: {str(e)}"
        )


@router.get("/summary", response_model=dict)
async def get_reserve_summary(
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Get a concise summary of reserve status.
    
    **Returns**: High-level overview including:
    - Overall completion percentage
    - Total balance vs target
    - Number of complete layers
    - Next priority layer
    """
    try:
        service = ReserveService(db)
        status_data = await service.get_reserve_status(current_user.id)
        
        # Calculate summary metrics
        complete_layers = sum(1 for layer in status_data['layers'] if layer['is_complete'])
        incomplete_layers = [layer for layer in status_data['layers'] if not layer['is_complete']]
        next_priority = incomplete_layers[0]['name'] if incomplete_layers else "All layers complete!"
        
        return {
            "total_balance": status_data['total_balance'],
            "total_target": status_data['total_target'],
            "completion_percentage": status_data['completion_percentage'],
            "complete_layers": complete_layers,
            "total_layers": 4,
            "next_priority": next_priority,
            "is_fully_funded": complete_layers == 4
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to generate summary: {str(e)}"
        )
