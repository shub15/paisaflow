"""
ML model service for managing predictions and model lifecycle.
"""
from typing import Dict, Optional
from datetime import datetime
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from loguru import logger

from ..models.prediction import Prediction
from ..models.user import User
from ..ml.inference.predictor import IncomePredictor
from ..ml.models.model_config import LSTMConfig
from ..config import get_settings

settings = get_settings()


class ModelService:
    """Service for ML model operations"""
    
    def __init__(self):
        """Initialize model service with predictor"""
        config = LSTMConfig(
            hidden_size=settings.LSTM_HIDDEN_SIZE,
            num_layers=settings.LSTM_NUM_LAYERS,
            sequence_length=settings.SEQUENCE_LENGTH
        )
        
        model_path = f"{settings.MODEL_PATH}/{settings.MODEL_VERSION}/best_model.pt"
        self.predictor = IncomePredictor(model_path, config)
    
    async def generate_prediction(
        self,
        user_id: int,
        db: AsyncSession,
        forecast_months: int = 3
    ) -> Prediction:
        """
        Generate and save income prediction for user.
        
        Args:
            user_id: User ID
            db: Database session
            forecast_months: Number of months to forecast
        
        Returns:
            Saved Prediction object
        """
        try:
            # Generate predictions
            pred_result = await self.predictor.predict(user_id, db, forecast_months)
            
            # Get current month and year
            now = datetime.now()
            prediction_month = (now.month % 12) + 1
            prediction_year = now.year if prediction_month > 1 else now.year + 1
            
            # Take first month predictions
            p10_income = pred_result['p10'][0]
            p50_income = pred_result['p50'][0]
            p90_income = pred_result['p90'][0]
            
            # Calculate budget tiers
            budget_tiers = self.predictor.predict_budget_tiers(
                p10_income, p50_income, p90_income
            )
            
            # Get current reserves (from user's transaction history)
            current_reserves = await self._get_current_reserves(user_id, db)
            
            # Calculate reserve strategy
            reserve_strategy = self.predictor.calculate_reserve_strategy(
                p50_income, current_reserves
            )
            
            # Create prediction record
            prediction = Prediction(
                user_id=user_id,
                prediction_month=prediction_month,
                prediction_year=prediction_year,
                p10_income=p10_income,
                p50_income=p50_income,
                p90_income=p90_income,
                survival_budget=budget_tiers['survival']['total_budget'],
                comfortable_budget=budget_tiers['comfortable']['total_budget'],
                surplus_budget=budget_tiers['surplus']['total_budget'],
                immediate_access_target=reserve_strategy['immediate_access']['target_amount'],
                short_term_buffer_target=reserve_strategy['short_term_buffer']['target_amount'],
                stability_fund_target=reserve_strategy['stability_fund']['target_amount'],
                opportunity_fund_target=reserve_strategy['opportunity_fund']['target_amount'],
                model_version=settings.MODEL_VERSION,
                confidence_score=pred_result['confidence_score'],
                features_used={
                    'forecast_months': forecast_months,
                    'budget_tiers': budget_tiers,
                    'reserve_strategy': reserve_strategy
                }
            )
            
            db.add(prediction)
            await db.commit()
            await db.refresh(prediction)
            
            logger.info(f"Prediction generated for user {user_id}")
            
            return prediction
        
        except Exception as e:
            logger.error(f"Error generating prediction for user {user_id}: {str(e)}")
            raise
    
    async def get_latest_prediction(
        self,
        user_id: int,
        db: AsyncSession
    ) -> Optional[Prediction]:
        """
        Get user's most recent prediction.
        
        Args:
            user_id: User ID
            db: Database session
        
        Returns:
            Latest Prediction or None
        """
        result = await db.execute(
            select(Prediction)
            .where(Prediction.user_id == user_id)
            .order_by(Prediction.created_at.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()
    
    async def _get_current_reserves(
        self,
        user_id: int,
        db: AsyncSession
    ) -> Dict[str, float]:
        """
        Calculate current reserve amounts from transaction history.
        
        Args:
            user_id: User ID
            db: Database session
        
        Returns:
            Dictionary with current amounts in each reserve layer
        """
        # Simplified: In production, track reserves in separate table
        # For now, return empty reserves
        return {
            'immediate_access': 0.0,
            'short_term_buffer': 0.0,
            'stability_fund': 0.0,
            'opportunity_fund': 0.0
        }
    
    async def determine_current_tier(
        self,
        user_id: int,
        db: AsyncSession
    ) -> str:
        """
        Determine which budget tier user should follow this month.
        
        Args:
            user_id: User ID
            db: Database session
        
        Returns:
            Tier name: 'survival', 'comfortable', or 'surplus'
        """
        from ..models.transaction import Transaction
        from sqlalchemy import func
        from datetime import timedelta
        
        # Get current month income
        now = datetime.now()
        month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        
        result = await db.execute(
            select(func.sum(Transaction.amount))
            .where(Transaction.user_id == user_id)
            .where(Transaction.transaction_type == "income")
            .where(Transaction.transaction_date >= month_start)
        )
        current_income = result.scalar() or 0.0
        
        # Get prediction
        prediction = await self.get_latest_prediction(user_id, db)
        
        if not prediction:
            return "comfortable"  # Default
        
        # Determine tier based on actual income vs predictions
        if current_income <= prediction.p10_income * 1.1:
            return "survival"
        elif current_income >= prediction.p90_income * 0.9:
            return "surplus"
        else:
            return "comfortable"
