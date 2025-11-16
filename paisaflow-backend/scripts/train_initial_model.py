"""
Script to train initial LSTM model with sample data.
"""
import asyncio
import sys
import os
import numpy as np

# Add the parent directory to the path so we can import app modules
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from app.ml.training.train_lstm import LSTMTrainer
from app.ml.models.model_config import LSTMConfig, TrainingConfig
from loguru import logger


def generate_sample_data(num_samples=1000):
    """Generate synthetic training data for initial model"""
    logger.info("Generating sample data...")
    
    # Generate synthetic income sequences
    sequence_length = 12
    input_size = 10
    
    X = []
    y = []
    
    for _ in range(num_samples):
        # Generate random income pattern
        base_income = np.random.uniform(10000, 50000)
        volatility = np.random.uniform(0.1, 0.5)
        
        sequence = []
        for i in range(sequence_length):
            income = base_income * (1 + np.random.normal(0, volatility))
            
            # Create features
            features = [
                income,  # income_amount
                np.random.randint(1, 31),  # day_of_month
                np.random.randint(1, 13),  # month
                np.random.randint(0, 2),   # is_weekend
                income * 0.9,  # rolling_mean_7d
                income * 0.95,  # rolling_mean_30d
                income * volatility,  # rolling_std_30d
                volatility,  # income_volatility
                np.random.randint(5, 20),  # transaction_count
                np.random.randint(0, 15)   # days_since_last_income
            ]
            
            sequence.append(features)
        
        X.append(sequence)
        y.append(base_income)
    
    return np.array(X), np.array(y)


async def train_initial_model():
    """Train and save initial LSTM model"""
    logger.info("Starting initial model training...")
    
    # Generate data
    X, y = generate_sample_data(num_samples=2000)
    
    # Initialize configs
    model_config = LSTMConfig()
    training_config = TrainingConfig()
    
    # Initialize trainer
    trainer = LSTMTrainer(model_config, training_config)
    
    # Prepare data
    train_loader, val_loader, test_loader = trainer.prepare_data(X, y)
    
    # Train model
    history = trainer.train(train_loader, val_loader)
    
    # Save final model
    trainer.save_checkpoint(
        training_config.checkpoint_dir,
        "initial_model.pt",
        epoch=len(history['train_loss']),
        val_loss=min(history['val_loss'])
    )
    
    logger.info("✅ Initial model training completed!")


if __name__ == "__main__":
    asyncio.run(train_initial_model())
