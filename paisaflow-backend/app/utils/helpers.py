from typing import Dict, List
from datetime import datetime


def format_currency(amount: float) -> str:
    """Format amount as currency"""
    return f"₹{amount:,.2f}"


def calculate_percentage_change(old_value: float, new_value: float) -> float:
    """Calculate percentage change between two values"""
    if old_value == 0:
        return 0
    return ((new_value - old_value) / abs(old_value)) * 100


def group_transactions_by_category(transactions: List[Dict]) -> Dict[str, List[Dict]]:
    """Group transactions by category"""
    grouped = {}
    for transaction in transactions:
        category = transaction.get("category", "Unknown")
        if category not in grouped:
            grouped[category] = []
        grouped[category].append(transaction)
    return grouped