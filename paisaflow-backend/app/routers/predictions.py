"""
Prediction API endpoints.
Handles ML-based income forecasting and recommendations.
"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional

from ..database import get_db
from ..schemas.prediction import PredictionResponse, PredictionRequest
from ..services.model_service import ModelService
from ..utils.security import get_current_active_user, require_premium_subscription
from ..models.user import User

router = APIRouter(prefix="/predictions", tags=["Predictions"])


@router.post("", response_model=PredictionResponse, status_code=status.HTTP_201_CREATED)
async def generate_prediction(
    request: PredictionRequest,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Generate new income prediction for current user.
    
    Uses LSTM model to forecast income percentiles (P10/P50/P90),
    calculate budget tiers, and recommend reserve strategy.
    
    Requires at least 12 months of transaction history.
    """
    model_service = ModelService()
    
    try:
        prediction = await model_service.generate_prediction(
            current_user.id, db, request.forecast_months
        )
        return PredictionResponse.model_validate(prediction)
    
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to generate prediction"
        )


@router.get("/latest", response_model=Optional[PredictionResponse])
async def get_latest_prediction(
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Get user's most recent prediction.
    
    Returns None if no predictions exist yet.
    """
    model_service = ModelService()
    prediction = await model_service.get_latest_prediction(current_user.id, db)
    
    if prediction:
        return PredictionResponse.model_validate(prediction)
    return None


@router.get("/current-tier")
async def get_current_tier(
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Determine which budget tier user should follow this month.
    
    Returns one of: 'survival', 'comfortable', or 'surplus'
    based on actual income vs predictions.
    """
    model_service = ModelService()
    tier = await model_service.determine_current_tier(current_user.id, db)
    
    prediction = await model_service.get_latest_prediction(current_user.id, db)
    
    return {
        "current_tier": tier,
        "recommendation": f"Follow the {tier} budget plan this month",
        "prediction_available": prediction is not None
    }
