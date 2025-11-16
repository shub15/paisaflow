"""
Configuration for LSTM model architecture and training.
Defines hyperparameters and model settings.
"""
from pydantic import BaseModel
from typing import List, Optional


class LSTMConfig(BaseModel):
    """Configuration for LSTM income forecasting model"""
    
    # Model Architecture
    input_size: int = 10  # Number of input features
    hidden_size: int = 64
    num_layers: int = 2
    dropout: float = 0.2
    bidirectional: bool = False
    
    # Sequence Settings
    sequence_length: int = 12  # Look back 12 months
    forecast_horizon: int = 3  # Predict next 3 months
    
    # Training Parameters
    batch_size: int = 32
    learning_rate: float = 0.001
    num_epochs: int = 100
    early_stopping_patience: int = 15
    
    # Data Processing
    train_test_split: float = 0.8
    validation_split: float = 0.1
    
    # Feature Engineering
    features: List[str] = [
        "income_amount",
        "day_of_month",
        "month",
        "is_weekend",
        "rolling_mean_7d",
        "rolling_mean_30d",
        "rolling_std_30d",
        "income_volatility",
        "transaction_count",
        "days_since_last_income"
    ]
    
    # Model Versioning
    model_name: str = "lstm_income_forecaster"
    version: str = "v1.0"
    
    # Percentile Calculation
    percentiles: List[int] = [10, 50, 90]  # P10, P50, P90
    monte_carlo_samples: int = 1000  # For uncertainty quantification


class TrainingConfig(BaseModel):
    """Configuration for model training process"""
    
    use_gpu: bool = True
    random_seed: int = 42
    checkpoint_dir: str = "./ml/checkpoints/"
    log_dir: str = "./ml/logs/"
    
    # Data Augmentation
    add_noise: bool = True
    noise_factor: float = 0.05
    
    # Regularization
    l2_regularization: float = 0.0001
    gradient_clip: float = 1.0
