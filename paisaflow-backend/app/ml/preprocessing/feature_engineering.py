"""
Feature engineering for income forecasting.
Creates time-based features and rolling statistics from transaction data.
"""
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import List, Dict
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from ...models.transaction import Transaction


class IncomeFeatureEngineer:
    """Feature engineering for irregular income prediction"""
    
    def __init__(self, sequence_length: int = 12):
        """
        Initialize feature engineer.
        
        Args:
            sequence_length: Number of historical periods to include
        """
        self.sequence_length = sequence_length
    
    async def prepare_user_data(
        self,
        user_id: int,
        db: AsyncSession,
        end_date: datetime = None
    ) -> pd.DataFrame:
        """
        Prepare feature matrix for a specific user.
        
        Args:
            user_id: User ID
            db: Database session
            end_date: End date for data collection (default: now)
        
        Returns:
            DataFrame with engineered features
        """
        if end_date is None:
            end_date = datetime.now()
        
        # Fetch income transactions
        result = await db.execute(
            select(Transaction)
            .where(Transaction.user_id == user_id)
            .where(Transaction.transaction_type == "income")
            .where(Transaction.transaction_date <= end_date)
            .order_by(Transaction.transaction_date)
        )
        transactions = result.scalars().all()
        
        if len(transactions) < self.sequence_length:
            raise ValueError(f"Insufficient data: Need at least {self.sequence_length} transactions")
        
        # Convert to DataFrame
        df = pd.DataFrame([{
            'date': t.transaction_date,
            'amount': t.amount,
            'category': t.category.value,
            'payment_method': t.payment_method
        } for t in transactions])
        
        # Create daily aggregation
        df['date'] = pd.to_datetime(df['date'])
        df = df.set_index('date')
        daily_income = df.resample('D')['amount'].sum().reset_index()
        daily_income.columns = ['date', 'income_amount']
        
        # Engineer features
        features_df = self._create_features(daily_income)
        
        return features_df
    
    def _create_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Create time-series features from daily income data.
        
        Args:
            df: DataFrame with date and income_amount columns
        
        Returns:
            DataFrame with engineered features
        """
        df = df.copy()
        df['date'] = pd.to_datetime(df['date'])
        
        # Time-based features
        df['day_of_week'] = df['date'].dt.dayofweek
        df['day_of_month'] = df['date'].dt.day
        df['month'] = df['date'].dt.month
        df['quarter'] = df['date'].dt.quarter
        df['is_weekend'] = (df['day_of_week'] >= 5).astype(int)
        df['is_month_start'] = (df['day_of_month'] <= 7).astype(int)
        df['is_month_end'] = (df['day_of_month'] >= 24).astype(int)
        
        # Rolling statistics
        df['rolling_mean_7d'] = df['income_amount'].rolling(window=7, min_periods=1).mean()
        df['rolling_mean_30d'] = df['income_amount'].rolling(window=30, min_periods=1).mean()
        df['rolling_std_30d'] = df['income_amount'].rolling(window=30, min_periods=1).std().fillna(0)
        df['rolling_max_30d'] = df['income_amount'].rolling(window=30, min_periods=1).max()
        df['rolling_min_30d'] = df['income_amount'].rolling(window=30, min_periods=1).min()
        
        # Income volatility (coefficient of variation)
        df['income_volatility'] = df['rolling_std_30d'] / (df['rolling_mean_30d'] + 1e-8)
        
        # Transaction patterns
        df['has_income'] = (df['income_amount'] > 0).astype(int)
        df['transaction_count'] = df['has_income'].rolling(window=30, min_periods=1).sum()
        
        # Days since last income
        income_dates = df[df['has_income'] == 1].index
        df['days_since_last_income'] = 0
        for i, row_date in enumerate(df.index):
            prev_income_dates = income_dates[income_dates < row_date]
            if len(prev_income_dates) > 0:
                df.loc[row_date, 'days_since_last_income'] = (row_date - prev_income_dates[-1]).days
        
        # Lag features
        df['income_lag_1'] = df['income_amount'].shift(1).fillna(0)
        df['income_lag_7'] = df['income_amount'].shift(7).fillna(0)
        df['income_lag_30'] = df['income_amount'].shift(30).fillna(0)
        
        # Fill any remaining NaN values
        df = df.fillna(0)
        
        return df
    
    def create_sequences(
        self,
        features_df: pd.DataFrame,
        target_col: str = 'income_amount'
    ) -> tuple:
        """
        Create sequences for LSTM training.
        
        Args:
            features_df: DataFrame with features
            target_col: Target column name
        
        Returns:
            Tuple of (X, y) where X is sequences and y is targets
        """
        feature_cols = [
            'income_amount', 'day_of_month', 'month', 'is_weekend',
            'rolling_mean_7d', 'rolling_mean_30d', 'rolling_std_30d',
            'income_volatility', 'transaction_count', 'days_since_last_income'
        ]
        
        # Normalize features
        from sklearn.preprocessing import StandardScaler
        scaler = StandardScaler()
        features_normalized = scaler.fit_transform(features_df[feature_cols])
        
        X, y = [], []
        
        for i in range(len(features_normalized) - self.sequence_length):
            X.append(features_normalized[i:i + self.sequence_length])
            y.append(features_df[target_col].iloc[i + self.sequence_length])
        
        return np.array(X), np.array(y), scaler
