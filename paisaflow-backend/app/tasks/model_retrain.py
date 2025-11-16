"""
Background tasks for ML model retraining.
"""
from loguru import logger
from datetime import datetime

from .celery_app import celery_app
from ..ml.training.train_lstm import LSTMTrainer
from ..ml.models.model_config import LSTMConfig, TrainingConfig
from ..ml.preprocessing.feature_engineering import IncomeFeatureEngineer
from ..database import AsyncSessionLocal
from ..models.user import User
from sqlalchemy import select


@celery_app.task(name='app.tasks.model_retrain.retrain_lstm_model')
def retrain_lstm_model():
    """
    Retrain LSTM model with latest data.
    Scheduled task that runs weekly.
    """
    import asyncio
    asyncio.run(_retrain_model_async())


async def _retrain_model_async():
    """Async implementation of model retraining"""
    logger.info("Starting model retraining...")
    
    async with AsyncSessionLocal() as db:
        try:
            # Collect training data from all users
            result = await db.execute(
                select(User).where(User.is_active == True)
            )
            users = result.scalars().all()
            
            # Prepare feature engineer
            feature_engineer = IncomeFeatureEngineer()
            
            all_X = []
            all_y = []
            
            for user in users:
                try:
                    # Prepare user data
                    features_df = await feature_engineer.prepare_user_data(user.id, db)
                    X, y, scaler = feature_engineer.create_sequences(features_df)
                    
                    all_X.extend(X)
                    all_y.extend(y)
                except Exception as e:
                    logger.warning(f"Failed to prepare data for user {user.id}: {str(e)}")
            
            if len(all_X) < 100:
                logger.warning("Insufficient data for retraining")
                return
            
            # Convert to numpy arrays
            import numpy as np
            all_X = np.array(all_X)
            all_y = np.array(all_y)
            
            # Initialize trainer
            model_config = LSTMConfig()
            training_config = TrainingConfig()
            
            trainer = LSTMTrainer(model_config, training_config)
            
            # Prepare data loaders
            train_loader, val_loader, test_loader = trainer.prepare_data(all_X, all_y)
            
            # Train model
            history = trainer.train(train_loader, val_loader)
            
            # Save model with timestamp
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            trainer.save_checkpoint(
                training_config.checkpoint_dir,
                f"retrained_model_{timestamp}.pt",
                epoch=len(history['train_loss']),
                val_loss=min(history['val_loss'])
            )
            
            logger.info(f"Model retraining completed. Best val loss: {min(history['val_loss']):.4f}")
        
        except Exception as e:
            logger.error(f"Model retraining failed: {str(e)}")
