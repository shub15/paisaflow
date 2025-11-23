"""
Data preparation module for LSTM income forecasting.
Handles transaction aggregation, time-series structuring, and sequence creation.
"""
import pandas as pd
import numpy as np
from typing import List, Tuple, Dict, Optional
from datetime import datetime, timedelta
from loguru import logger


def prepare_transaction_data(
    transactions: List[Dict],
    user_id: Optional[int] = None
) -> pd.DataFrame:
    """
    Prepare transaction data for ML models.
    
    Converts raw transaction list into a structured DataFrame with
    proper date handling and categorical encoding.
    
    Args:
        transactions: List of transaction dictionaries
        user_id: Optional user ID for logging
        
    Returns:
        DataFrame with cleaned and structured transaction data
    """
    if not transactions:
        logger.warning(f"No transactions provided for user {user_id}")
        return pd.DataFrame()
    
    # Convert to DataFrame
    df = pd.DataFrame(transactions)
    
    # Ensure required columns exist
    required_cols = ['amount', 'transaction_type', 'transaction_date']
    missing_cols = [col for col in required_cols if col not in df.columns]
    if missing_cols:
        raise ValueError(f"Missing required columns: {missing_cols}")
    
    # Convert transaction_date to datetime
    df['transaction_date'] = pd.to_datetime(df['transaction_date'])
    
    # Sort by date
    df = df.sort_values('transaction_date').reset_index(drop=True)
    
    # Add derived time features
    df['year'] = df['transaction_date'].dt.year
    df['month'] = df['transaction_date'].dt.month
    df['day'] = df['transaction_date'].dt.day
    df['day_of_week'] = df['transaction_date'].dt.dayofweek
    df['week_of_year'] = df['transaction_date'].dt.isocalendar().week
    
    # Ensure amount is positive
    df['amount'] = df['amount'].abs()
    
    logger.info(f"Prepared {len(df)} transactions for user {user_id}")
    
    return df


def aggregate_by_period(
    df: pd.DataFrame,
    period: str = 'M',
    transaction_type: Optional[str] = None
) -> pd.DataFrame:
    """
    Aggregate transactions by time period.
    
    Args:
        df: Transaction DataFrame
        period: Pandas period string ('D', 'W', 'M', 'Q', 'Y')
        transaction_type: Filter by 'income' or 'expense', None for both
        
    Returns:
        DataFrame with aggregated values by period
    """
    if df.empty:
        return pd.DataFrame()
    
    # Filter by transaction type if specified
    if transaction_type:
        df = df[df['transaction_type'] == transaction_type].copy()
    
    # Set transaction_date as index
    df_indexed = df.set_index('transaction_date')
    
    # Aggregate by period
    aggregated = df_indexed.groupby(pd.Grouper(freq=period)).agg({
        'amount': ['sum', 'mean', 'count', 'std', 'min', 'max']
    })
    
    # Flatten column names
    aggregated.columns = ['_'.join(col).strip() for col in aggregated.columns.values]
    aggregated = aggregated.reset_index()
    
    # Rename for clarity
    aggregated.rename(columns={
        'amount_sum': 'total_amount',
        'amount_mean': 'avg_amount',
        'amount_count': 'transaction_count',
        'amount_std': 'amount_std',
        'amount_min': 'min_amount',
        'amount_max': 'max_amount'
    }, inplace=True)
    
    # Fill NaN std with 0 (happens when only 1 transaction in period)
    aggregated['amount_std'] = aggregated['amount_std'].fillna(0)
    
    return aggregated


def create_income_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Create income-specific features from transaction data.
    
    Separates income and expenses, calculates net income,
    and creates income-focused metrics.
    
    Args:
        df: Transaction DataFrame with 'transaction_type' column
        
    Returns:
        DataFrame with income features by month
    """
    if df.empty:
        return pd.DataFrame()
    
    # Aggregate income by month
    income_df = aggregate_by_period(df, period='M', transaction_type='income')
    income_df.rename(columns={
        'total_amount': 'total_income',
        'avg_amount': 'avg_income_per_transaction',
        'transaction_count': 'income_transaction_count',
        'amount_std': 'income_std',
        'min_amount': 'min_income',
        'max_amount': 'max_income'
    }, inplace=True)
    
    # Aggregate expenses by month
    expense_df = aggregate_by_period(df, period='M', transaction_type='expense')
    expense_df.rename(columns={
        'total_amount': 'total_expense',
        'avg_amount': 'avg_expense_per_transaction',
        'transaction_count': 'expense_transaction_count',
        'amount_std': 'expense_std',
        'min_amount': 'min_expense',
        'max_amount': 'max_expense'
    }, inplace=True)
    
    # Merge income and expenses
    features = pd.merge(
        income_df,
        expense_df,
        on='transaction_date',
        how='outer',
        suffixes=('_income', '_expense')
    )
    
    # Fill missing values with 0
    features = features.fillna(0)
    
    # Calculate net income
    features['net_income'] = features['total_income'] - features['total_expense']
    
    # Calculate income-to-expense ratio (avoid division by zero)
    features['income_expense_ratio'] = np.where(
        features['total_expense'] > 0,
        features['total_income'] / features['total_expense'],
        features['total_income']
    )
    
    # Calculate savings rate
    features['savings_rate'] = np.where(
        features['total_income'] > 0,
        features['net_income'] / features['total_income'],
        0
    )
    
    return features


def handle_missing_periods(
    df: pd.DataFrame,
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    freq: str = 'M'
) -> pd.DataFrame:
    """
    Fill missing time periods with appropriate values.
    
    Creates a complete date range and fills missing periods
    with interpolated or zero values.
    
    Args:
        df: DataFrame with 'transaction_date' column
        start_date: Start date for range (defaults to first date in df)
        end_date: End date for range (defaults to last date in df)
        freq: Frequency string ('D', 'W', 'M')
        
    Returns:
        DataFrame with all periods filled
    """
    if df.empty:
        return df
    
    # Determine date range
    if start_date is None:
        start_date = df['transaction_date'].min()
    if end_date is None:
        end_date = df['transaction_date'].max()
    
    # Create complete date range
    date_range = pd.date_range(start=start_date, end=end_date, freq=freq)
    complete_df = pd.DataFrame({'transaction_date': date_range})
    
    # Merge with existing data
    filled_df = pd.merge(
        complete_df,
        df,
        on='transaction_date',
        how='left'
    )
    
    # Fill missing values
    # For count columns, fill with 0
    count_cols = [col for col in filled_df.columns if 'count' in col.lower()]
    filled_df[count_cols] = filled_df[count_cols].fillna(0)
    
    # For amount columns, use forward fill then backward fill
    amount_cols = [col for col in filled_df.columns if 'amount' in col.lower() or 'income' in col.lower() or 'expense' in col.lower()]
    filled_df[amount_cols] = filled_df[amount_cols].fillna(method='ffill').fillna(method='bfill').fillna(0)
    
    # For ratio and rate columns, fill with median or 0
    ratio_cols = [col for col in filled_df.columns if 'ratio' in col.lower() or 'rate' in col.lower()]
    for col in ratio_cols:
        median_val = filled_df[col].median()
        filled_df[col] = filled_df[col].fillna(median_val if not pd.isna(median_val) else 0)
    
    return filled_df


def create_sequences(
    data: np.ndarray,
    seq_length: int,
    forecast_horizon: int = 1,
    stride: int = 1
) -> Tuple[np.ndarray, np.ndarray]:
    """
    Create sequences for LSTM training.
    
    Converts time-series data into input-output pairs for supervised learning.
    
    Args:
        data: 2D array of shape (n_samples, n_features)
        seq_length: Length of input sequence (lookback window)
        forecast_horizon: Number of future steps to predict
        stride: Step size for sliding window
        
    Returns:
        Tuple of (X, y) where:
            X: Input sequences of shape (n_sequences, seq_length, n_features)
            y: Target values of shape (n_sequences, forecast_horizon)
    """
    if len(data) < seq_length + forecast_horizon:
        logger.warning(f"Insufficient data: {len(data)} samples, need at least {seq_length + forecast_horizon}")
        return np.array([]), np.array([])
    
    X, y = [], []
    
    for i in range(0, len(data) - seq_length - forecast_horizon + 1, stride):
        # Input sequence
        X.append(data[i:i + seq_length])
        
        # Target (next forecast_horizon values of first feature, assumed to be income)
        y.append(data[i + seq_length:i + seq_length + forecast_horizon, 0])
    
    X = np.array(X)
    y = np.array(y)
    
    logger.info(f"Created {len(X)} sequences with shape X: {X.shape}, y: {y.shape}")
    
    return X, y


def normalize_features(
    df: pd.DataFrame,
    exclude_cols: Optional[List[str]] = None
) -> Tuple[pd.DataFrame, Dict[str, Tuple[float, float]]]:
    """
    Normalize features using min-max scaling.
    
    Args:
        df: DataFrame to normalize
        exclude_cols: Columns to exclude from normalization
        
    Returns:
        Tuple of (normalized_df, normalization_params)
        normalization_params is a dict mapping column names to (min, max) tuples
    """
    if exclude_cols is None:
        exclude_cols = ['transaction_date']
    
    normalized_df = df.copy()
    normalization_params = {}
    
    # Get numeric columns
    numeric_cols = df.select_dtypes(include=[np.number]).columns
    cols_to_normalize = [col for col in numeric_cols if col not in exclude_cols]
    
    for col in cols_to_normalize:
        min_val = df[col].min()
        max_val = df[col].max()
        
        # Avoid division by zero
        if max_val - min_val > 0:
            normalized_df[col] = (df[col] - min_val) / (max_val - min_val)
            normalization_params[col] = (min_val, max_val)
        else:
            normalized_df[col] = 0
            normalization_params[col] = (min_val, min_val)
    
    return normalized_df, normalization_params


def denormalize_predictions(
    predictions: np.ndarray,
    normalization_params: Dict[str, Tuple[float, float]],
    feature_name: str = 'total_income'
) -> np.ndarray:
    """
    Denormalize predictions back to original scale.
    
    Args:
        predictions: Normalized predictions
        normalization_params: Dict from normalize_features
        feature_name: Name of the feature to denormalize
        
    Returns:
        Denormalized predictions
    """
    if feature_name not in normalization_params:
        logger.warning(f"Feature {feature_name} not found in normalization params")
        return predictions
    
    min_val, max_val = normalization_params[feature_name]
    
    # Reverse min-max scaling
    denormalized = predictions * (max_val - min_val) + min_val
    
    return denormalized


def prepare_user_data_for_training(
    transactions: List[Dict],
    user_id: int,
    seq_length: int = 12,
    forecast_horizon: int = 3,
    min_months: int = 6
) -> Optional[Dict]:
    """
    Complete pipeline to prepare user data for LSTM training.
    
    Args:
        transactions: List of user transactions
        user_id: User ID
        seq_length: LSTM sequence length
        forecast_horizon: Number of months to forecast
        min_months: Minimum months of data required
        
    Returns:
        Dict containing X, y, normalization_params, and feature_names
        or None if insufficient data
    """
    try:
        # Step 1: Prepare transaction data
        df = prepare_transaction_data(transactions, user_id)
        
        if df.empty:
            logger.warning(f"No transaction data for user {user_id}")
            return None
        
        # Step 2: Create income features
        features_df = create_income_features(df)
        
        if len(features_df) < min_months:
            logger.warning(f"Insufficient data for user {user_id}: {len(features_df)} months, need {min_months}")
            return None
        
        # Step 3: Handle missing periods
        features_df = handle_missing_periods(features_df)
        
        # Step 4: Normalize features
        normalized_df, norm_params = normalize_features(
            features_df,
            exclude_cols=['transaction_date']
        )
        
        # Step 5: Convert to numpy array (exclude date column)
        feature_cols = [col for col in normalized_df.columns if col != 'transaction_date']
        data_array = normalized_df[feature_cols].values
        
        # Step 6: Create sequences
        X, y = create_sequences(
            data_array,
            seq_length=seq_length,
            forecast_horizon=forecast_horizon
        )
        
        if len(X) == 0:
            logger.warning(f"Could not create sequences for user {user_id}")
            return None
        
        logger.info(f"Successfully prepared data for user {user_id}: X shape {X.shape}, y shape {y.shape}")
        
        return {
            'X': X,
            'y': y,
            'normalization_params': norm_params,
            'feature_names': feature_cols,
            'n_features': len(feature_cols)
        }
        
    except Exception as e:
        logger.error(f"Error preparing data for user {user_id}: {str(e)}")
        return None