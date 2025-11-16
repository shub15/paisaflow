"""
Training script for LSTM income forecasting model.
Handles model training, validation, and checkpointing.
"""
import torch
import torch.nn as nn
import torch.optim as optim
from torch.utils.data import Dataset, DataLoader, TensorDataset
import numpy as np
from pathlib import Path
from typing import Tuple, Dict
import json
from datetime import datetime
from loguru import logger

from ..models.lstm_forecaster import LSTMIncomeForecaster, CombinedQuantileLoss
from ..models.model_config import LSTMConfig, TrainingConfig


class LSTMTrainer:
    """Trainer class for LSTM income forecasting model"""
    
    def __init__(
        self,
        model_config: LSTMConfig,
        training_config: TrainingConfig
    ):
        """
        Initialize trainer.
        
        Args:
            model_config: Model architecture configuration
            training_config: Training process configuration
        """
        self.model_config = model_config
        self.training_config = training_config
        
        # Set random seed for reproducibility
        torch.manual_seed(training_config.random_seed)
        np.random.seed(training_config.random_seed)
        
        # Device configuration
        self.device = torch.device('cuda' if training_config.use_gpu and torch.cuda.is_available() else 'cpu')
        logger.info(f"Using device: {self.device}")
        
        # Initialize model
        self.model = LSTMIncomeForecaster(
            input_size=model_config.input_size,
            hidden_size=model_config.hidden_size,
            num_layers=model_config.num_layers,
            dropout=model_config.dropout,
            bidirectional=model_config.bidirectional,
            forecast_horizon=model_config.forecast_horizon
        ).to(self.device)
        
        # Loss function
        self.criterion = CombinedQuantileLoss()
        
        # Optimizer
        self.optimizer = optim.Adam(
            self.model.parameters(),
            lr=model_config.learning_rate,
            weight_decay=training_config.l2_regularization
        )
        
        # Learning rate scheduler
        self.scheduler = optim.lr_scheduler.ReduceLROnPlateau(
            self.optimizer,
            mode='min',
            factor=0.5,
            patience=5,
            # verbose=True
        )
        
        # Training history
        self.history = {
            'train_loss': [],
            'val_loss': [],
            'learning_rates': []
        }
    
    def prepare_data(
        self,
        X: np.ndarray,
        y: np.ndarray
    ) -> Tuple[DataLoader, DataLoader, DataLoader]:
        """
        Prepare data loaders for training.
        
        Args:
            X: Input sequences
            y: Target values
        
        Returns:
            Tuple of (train_loader, val_loader, test_loader)
        """
        # Split data
        total_samples = len(X)
        train_size = int(total_samples * self.model_config.train_test_split)
        val_size = int(total_samples * self.model_config.validation_split)
        
        X_train = X[:train_size]
        y_train = y[:train_size]
        
        X_val = X[train_size:train_size + val_size]
        y_val = y[train_size:train_size + val_size]
        
        X_test = X[train_size + val_size:]
        y_test = y[train_size + val_size:]
        
        # Convert to PyTorch tensors
        X_train_tensor = torch.FloatTensor(X_train)
        y_train_tensor = torch.FloatTensor(y_train).unsqueeze(1).repeat(1, self.model_config.forecast_horizon)
        
        X_val_tensor = torch.FloatTensor(X_val)
        y_val_tensor = torch.FloatTensor(y_val).unsqueeze(1).repeat(1, self.model_config.forecast_horizon)
        
        X_test_tensor = torch.FloatTensor(X_test)
        y_test_tensor = torch.FloatTensor(y_test).unsqueeze(1).repeat(1, self.model_config.forecast_horizon)
        
        # Create datasets
        train_dataset = TensorDataset(X_train_tensor, y_train_tensor)
        val_dataset = TensorDataset(X_val_tensor, y_val_tensor)
        test_dataset = TensorDataset(X_test_tensor, y_test_tensor)
        
        # Create data loaders
        train_loader = DataLoader(
            train_dataset,
            batch_size=self.model_config.batch_size,
            shuffle=True
        )
        val_loader = DataLoader(
            val_dataset,
            batch_size=self.model_config.batch_size,
            shuffle=False
        )
        test_loader = DataLoader(
            test_dataset,
            batch_size=self.model_config.batch_size,
            shuffle=False
        )
        
        return train_loader, val_loader, test_loader
    
    def train_epoch(self, train_loader: DataLoader) -> float:
        """
        Train for one epoch.
        
        Args:
            train_loader: Training data loader
        
        Returns:
            Average training loss for the epoch
        """
        self.model.train()
        total_loss = 0
        
        for batch_X, batch_y in train_loader:
            batch_X = batch_X.to(self.device)
            batch_y = batch_y.to(self.device)
            
            # Zero gradients
            self.optimizer.zero_grad()
            
            # Forward pass
            p10, p50, p90 = self.model(batch_X)
            
            # Compute loss
            loss = self.criterion(p10, p50, p90, batch_y)
            
            # Backward pass
            loss.backward()
            
            # Gradient clipping
            torch.nn.utils.clip_grad_norm_(
                self.model.parameters(),
                self.training_config.gradient_clip
            )
            
            # Update weights
            self.optimizer.step()
            
            total_loss += loss.item()
        
        return total_loss / len(train_loader)
    
    def validate(self, val_loader: DataLoader) -> float:
        """
        Validate the model.
        
        Args:
            val_loader: Validation data loader
        
        Returns:
            Average validation loss
        """
        self.model.eval()
        total_loss = 0
        
        with torch.no_grad():
            for batch_X, batch_y in val_loader:
                batch_X = batch_X.to(self.device)
                batch_y = batch_y.to(self.device)
                
                # Forward pass
                p10, p50, p90 = self.model(batch_X)
                
                # Compute loss
                loss = self.criterion(p10, p50, p90, batch_y)
                
                total_loss += loss.item()
        
        return total_loss / len(val_loader)
    
    def train(
        self,
        train_loader: DataLoader,
        val_loader: DataLoader,
        checkpoint_dir: str = None
    ) -> Dict:
        """
        Full training loop with early stopping.
        
        Args:
            train_loader: Training data loader
            val_loader: Validation data loader
            checkpoint_dir: Directory to save checkpoints
        
        Returns:
            Training history dictionary
        """
        if checkpoint_dir is None:
            checkpoint_dir = self.training_config.checkpoint_dir
        
        Path(checkpoint_dir).mkdir(parents=True, exist_ok=True)
        
        best_val_loss = float('inf')
        patience_counter = 0
        
        logger.info("Starting training...")
        
        for epoch in range(self.model_config.num_epochs):
            # Train
            train_loss = self.train_epoch(train_loader)
            
            # Validate
            val_loss = self.validate(val_loader)
            
            # Update scheduler
            self.scheduler.step(val_loss)
            
            # Log progress
            current_lr = self.optimizer.param_groups[0]['lr']
            logger.info(
                f"Epoch {epoch + 1}/{self.model_config.num_epochs} - "
                f"Train Loss: {train_loss:.4f}, Val Loss: {val_loss:.4f}, "
                f"LR: {current_lr:.6f}"
            )
            
            # Save history
            self.history['train_loss'].append(train_loss)
            self.history['val_loss'].append(val_loss)
            self.history['learning_rates'].append(current_lr)
            
            # Check for improvement
            if val_loss < best_val_loss:
                best_val_loss = val_loss
                patience_counter = 0
                
                # Save best model
                self.save_checkpoint(
                    checkpoint_dir,
                    f"best_model_epoch_{epoch + 1}.pt",
                    epoch,
                    val_loss
                )
                logger.info(f"✓ New best model saved (Val Loss: {val_loss:.4f})")
            else:
                patience_counter += 1
            
            # Early stopping
            if patience_counter >= self.model_config.early_stopping_patience:
                logger.info(f"Early stopping triggered after {epoch + 1} epochs")
                break
        
        logger.info("Training completed!")
        return self.history
    
    def save_checkpoint(
        self,
        checkpoint_dir: str,
        filename: str,
        epoch: int,
        val_loss: float
    ):
        """Save model checkpoint"""
        checkpoint_path = Path(checkpoint_dir) / filename
        
        torch.save({
            'epoch': epoch,
            'model_state_dict': self.model.state_dict(),
            'optimizer_state_dict': self.optimizer.state_dict(),
            'val_loss': val_loss,
            'model_config': self.model_config.model_dump(),
            'training_config': self.training_config.model_dump(),
            'history': self.history
        }, checkpoint_path)
    
    def load_checkpoint(self, checkpoint_path: str):
        """Load model from checkpoint"""
        checkpoint = torch.load(checkpoint_path, map_location=self.device)
        self.model.load_state_dict(checkpoint['model_state_dict'])
        self.optimizer.load_state_dict(checkpoint['optimizer_state_dict'])
        self.history = checkpoint['history']
        logger.info(f"Checkpoint loaded from {checkpoint_path}")
