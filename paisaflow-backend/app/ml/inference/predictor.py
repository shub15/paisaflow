"""
Inference engine for LSTM model predictions.
Handles real-time prediction serving and batch inference.
"""
import torch
import numpy as np
from pathlib import Path
from typing import Dict, List, Tuple
from loguru import logger
from sqlalchemy.ext.asyncio import AsyncSession

from ..models.lstm_forecaster import LSTMIncomeForecaster
from ..models.model_config import LSTMConfig
from ..preprocessing.feature_engineering import IncomeFeatureEngineer


class IncomePredictor:
    """Prediction service for income forecasting"""
    
    def __init__(self, model_path: str, config: LSTMConfig):
        """
        Initialize predictor with trained model.
        
        Args:
            model_path: Path to saved model checkpoint
            config: Model configuration
        """
        self.config = config
        self.device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
        
        # Load model
        self.model = LSTMIncomeForecaster(
            input_size=config.input_size,
            hidden_size=config.hidden_size,
            num_layers=config.num_layers,
            dropout=config.dropout,
            bidirectional=config.bidirectional,
            forecast_horizon=config.forecast_horizon
        ).to(self.device)
        
        # Load checkpoint
        checkpoint = torch.load(model_path, map_location=self.device)
        self.model.load_state_dict(checkpoint['model_state_dict'])
        self.model.eval()
        
        # Feature engineer
        self.feature_engineer = IncomeFeatureEngineer(
            sequence_length=config.sequence_length
        )
        
        logger.info(f"Model loaded from {model_path}")
    
    async def predict(
        self,
        user_id: int,
        db: AsyncSession,
        forecast_months: int = 3
    ) -> Dict:
        """
        Generate income predictions for a user.
        
        Args:
            user_id: User ID to predict for
            db: Database session
            forecast_months: Number of months to forecast
        
        Returns:
            Dictionary with P10, P50, P90 predictions and confidence
        """
        try:
            # Prepare features
            features_df = await self.feature_engineer.prepare_user_data(user_id, db)
            
            # Create sequences
            X, y, scaler = self.feature_engineer.create_sequences(features_df)
            
            if len(X) == 0:
                raise ValueError("Insufficient data for prediction")
            
            # Take the last sequence for prediction
            last_sequence = torch.FloatTensor(X[-1:]).to(self.device)
            
            # Predict
            with torch.no_grad():
                p10, p50, p90 = self.model(last_sequence)
            
            # Convert to numpy and take first forecast month
            p10_pred = p10.cpu().numpy()[0][:forecast_months]
            p50_pred = p50.cpu().numpy()[0][:forecast_months]
            p90_pred = p90.cpu().numpy()[0][:forecast_months]
            
            # Calculate confidence score
            confidence = self._calculate_confidence(features_df)
            
            return {
                'p10': p10_pred.tolist(),
                'p50': p50_pred.tolist(),
                'p90': p90_pred.tolist(),
                'confidence_score': confidence,
                'forecast_months': forecast_months
            }
        
        except Exception as e:
            logger.error(f"Prediction error for user {user_id}: {str(e)}")
            raise
    
    def _calculate_confidence(self, features_df) -> float:
        """
        Calculate prediction confidence based on data quality.
        
        Args:
            features_df: Feature DataFrame
        
        Returns:
            Confidence score between 0 and 1
        """
        # Factors affecting confidence:
        # 1. Data completeness
        # 2. Income regularity
        # 3. Historical volatility
        
        data_points = len(features_df)
        completeness = min(data_points / (self.config.sequence_length * 30), 1.0)
        
        # Income regularity (transaction frequency)
        transaction_frequency = features_df['has_income'].mean()
        
        # Volatility penalty
        avg_volatility = features_df['income_volatility'].mean()
        volatility_penalty = np.exp(-avg_volatility)  # Lower is better
        
        # Weighted confidence
        confidence = (
            0.4 * completeness +
            0.3 * transaction_frequency +
            0.3 * volatility_penalty
        )
        
        return float(np.clip(confidence, 0.0, 1.0))
    
    def predict_budget_tiers(
        self,
        p10: float,
        p50: float,
        p90: float
    ) -> Dict[str, Dict]:
        """
        Calculate budget recommendations for each tier.
        
        Args:
            p10: P10 income prediction
            p50: P50 income prediction
            p90: P90 income prediction
        
        Returns:
            Dictionary with survival, comfortable, and surplus budget tiers
        """
        # Budget allocation percentages
        allocations = {
            'survival': {
                'essentials': 0.70,  # Food, rent, utilities
                'transport': 0.15,
                'healthcare': 0.10,
                'reserve': 0.05,
            },
            'comfortable': {
                'essentials': 0.50,
                'transport': 0.15,
                'healthcare': 0.10,
                'reserve': 0.15,
                'discretionary': 0.10,
            },
            'surplus': {
                'essentials': 0.40,
                'transport': 0.10,
                'healthcare': 0.08,
                'reserve': 0.25,
                'investment': 0.12,
                'discretionary': 0.05,
            }
        }
        
        tiers = {}
        
        for tier_name, income in [('survival', p10), ('comfortable', p50), ('surplus', p90)]:
            allocation = allocations[tier_name]
            
            tiers[tier_name] = {
                'tier_name': tier_name.capitalize(),
                'total_budget': income,
                'recommended_allocation': {
                    category: income * percentage
                    for category, percentage in allocation.items()
                },
                'reserve_contribution': income * allocation.get('reserve', 0),
                'discretionary_spending': income * allocation.get('discretionary', 0)
            }
        
        return tiers
    
    def calculate_reserve_strategy(
        self,
        p50_income: float,
        current_reserves: Dict[str, float]
    ) -> Dict:
        """
        Calculate four-layer reserve fund strategy.
        
        Args:
            p50_income: Median monthly income
            current_reserves: Current amounts in each reserve layer
        
        Returns:
            Reserve strategy with targets and progress
        """
        # Calculate targets based on P50 income
        weekly_expenses = p50_income * 0.25  # Assume 1 week = 25% of monthly
        monthly_expenses = p50_income * 0.70  # 70% for expenses
        
        targets = {
            'immediate_access': weekly_expenses * 1,  # 1 week
            'short_term_buffer': weekly_expenses * 3,  # 3 weeks
            'stability_fund': monthly_expenses * 2.5,  # 2.5 months
            'opportunity_fund': monthly_expenses * 1.0,  # 1 month
        }
        
        strategy = {}
        
        for layer, target in targets.items():
            current = current_reserves.get(layer, 0.0)
            progress = min((current / target) * 100, 100) if target > 0 else 0
            
            strategy[layer] = {
                'target_amount': round(target, 2),
                'current_amount': round(current, 2),
                'progress_percentage': round(progress, 2),
                'remaining': round(max(0, target - current), 2)
            }
        
        return strategy
