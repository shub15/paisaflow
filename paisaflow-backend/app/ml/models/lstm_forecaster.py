"""
LSTM neural network for income forecasting.
Predicts income distribution (P10/P50/P90) for irregular income users.
"""
import torch
import torch.nn as nn
from typing import Tuple, Optional
import numpy as np


class LSTMIncomeForecaster(nn.Module):
    """
    LSTM-based model for forecasting irregular income patterns.
    
    Architecture:
        - Multi-layer bidirectional LSTM
        - Dropout for regularization
        - Quantile regression outputs (P10, P50, P90)
    """
    
    def __init__(
        self,
        input_size: int = 10,
        hidden_size: int = 64,
        num_layers: int = 2,
        dropout: float = 0.2,
        bidirectional: bool = False,
        forecast_horizon: int = 3
    ):
        """
        Initialize LSTM forecaster.
        
        Args:
            input_size: Number of input features
            hidden_size: Number of LSTM hidden units
            num_layers: Number of stacked LSTM layers
            dropout: Dropout probability
            bidirectional: Whether to use bidirectional LSTM
            forecast_horizon: Number of future periods to predict
        """
        super(LSTMIncomeForecaster, self).__init__()
        
        self.input_size = input_size
        self.hidden_size = hidden_size
        self.num_layers = num_layers
        self.bidirectional = bidirectional
        self.forecast_horizon = forecast_horizon
        
        # Calculate actual hidden size (doubles if bidirectional)
        self.num_directions = 2 if bidirectional else 1
        self.lstm_output_size = hidden_size * self.num_directions
        
        # LSTM layers
        self.lstm = nn.LSTM(
            input_size=input_size,
            hidden_size=hidden_size,
            num_layers=num_layers,
            dropout=dropout if num_layers > 1 else 0,
            bidirectional=bidirectional,
            batch_first=True
        )
        
        # Dropout layer
        self.dropout = nn.Dropout(dropout)
        
        # Output layers for quantile regression
        # Three separate heads for P10, P50, P90
        self.fc_p10 = nn.Sequential(
            nn.Linear(self.lstm_output_size, hidden_size // 2),
            nn.ReLU(),
            nn.Dropout(dropout),
            nn.Linear(hidden_size // 2, forecast_horizon)
        )
        
        self.fc_p50 = nn.Sequential(
            nn.Linear(self.lstm_output_size, hidden_size // 2),
            nn.ReLU(),
            nn.Dropout(dropout),
            nn.Linear(hidden_size // 2, forecast_horizon)
        )
        
        self.fc_p90 = nn.Sequential(
            nn.Linear(self.lstm_output_size, hidden_size // 2),
            nn.ReLU(),
            nn.Dropout(dropout),
            nn.Linear(hidden_size // 2, forecast_horizon)
        )
    
    def forward(
        self,
        x: torch.Tensor,
        hidden: Optional[Tuple[torch.Tensor, torch.Tensor]] = None
    ) -> Tuple[torch.Tensor, torch.Tensor, torch.Tensor]:
        """
        Forward pass through the network.
        
        Args:
            x: Input tensor of shape (batch_size, sequence_length, input_size)
            hidden: Optional initial hidden state
        
        Returns:
            Tuple of (p10_predictions, p50_predictions, p90_predictions)
            Each with shape (batch_size, forecast_horizon)
        """
        # LSTM forward pass
        lstm_out, hidden = self.lstm(x, hidden)
        
        # Take the last output from LSTM sequence
        last_output = lstm_out[:, -1, :]
        
        # Apply dropout
        last_output = self.dropout(last_output)
        
        # Generate predictions for each percentile
        p10 = self.fc_p10(last_output)
        p50 = self.fc_p50(last_output)
        p90 = self.fc_p90(last_output)
        
        # Ensure ordering: P10 <= P50 <= P90
        # Using softplus to ensure positive values and correct ordering
        p10 = torch.nn.functional.softplus(p10)
        p50 = p10 + torch.nn.functional.softplus(p50)
        p90 = p50 + torch.nn.functional.softplus(p90)
        
        return p10, p50, p90
    
    def init_hidden(self, batch_size: int, device: str = 'cpu') -> Tuple[torch.Tensor, torch.Tensor]:
        """
        Initialize hidden state for LSTM.
        
        Args:
            batch_size: Batch size
            device: Device to create tensors on
        
        Returns:
            Tuple of (h0, c0) hidden states
        """
        h0 = torch.zeros(
            self.num_layers * self.num_directions,
            batch_size,
            self.hidden_size
        ).to(device)
        
        c0 = torch.zeros(
            self.num_layers * self.num_directions,
            batch_size,
            self.hidden_size
        ).to(device)
        
        return (h0, c0)


class QuantileLoss(nn.Module):
    """
    Quantile loss function for training quantile regression.
    Also known as pinball loss.
    """
    
    def __init__(self, quantile: float):
        """
        Initialize quantile loss.
        
        Args:
            quantile: Target quantile (e.g., 0.1 for P10, 0.5 for P50)
        """
        super(QuantileLoss, self).__init__()
        self.quantile = quantile
    
    def forward(self, predictions: torch.Tensor, targets: torch.Tensor) -> torch.Tensor:
        """
        Compute quantile loss.
        
        Args:
            predictions: Model predictions
            targets: Ground truth values
        
        Returns:
            Quantile loss value
        """
        errors = targets - predictions
        loss = torch.max(
            self.quantile * errors,
            (self.quantile - 1) * errors
        )
        return torch.mean(loss)


class CombinedQuantileLoss(nn.Module):
    """
    Combined loss for training all three quantiles simultaneously.
    """
    
    def __init__(self, quantiles: list = [0.1, 0.5, 0.9]):
        """
        Initialize combined quantile loss.
        
        Args:
            quantiles: List of target quantiles
        """
        super(CombinedQuantileLoss, self).__init__()
        self.loss_p10 = QuantileLoss(quantiles[0])
        self.loss_p50 = QuantileLoss(quantiles[1])
        self.loss_p90 = QuantileLoss(quantiles[2])
    
    def forward(
        self,
        p10_pred: torch.Tensor,
        p50_pred: torch.Tensor,
        p90_pred: torch.Tensor,
        targets: torch.Tensor
    ) -> torch.Tensor:
        """
        Compute combined loss for all quantiles.
        
        Args:
            p10_pred: P10 predictions
            p50_pred: P50 predictions
            p90_pred: P90 predictions
            targets: Ground truth values
        
        Returns:
            Combined loss value
        """
        loss_10 = self.loss_p10(p10_pred, targets)
        loss_50 = self.loss_p50(p50_pred, targets)
        loss_90 = self.loss_p90(p90_pred, targets)
        
        # Weighted combination (P50 gets higher weight)
        total_loss = 0.25 * loss_10 + 0.5 * loss_50 + 0.25 * loss_90
        
        return total_loss
