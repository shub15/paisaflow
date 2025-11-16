import pytest
from app.schemas.transaction import TransactionCreate


def test_transaction_create():
    transaction_data = {
        "amount": 100.0,
        "description": "Test transaction",
        "category": "Food",
        "transaction_date": "2023-01-01T00:00:00"
    }
    transaction = TransactionCreate(**transaction_data)
    assert transaction.amount == 100.0
    assert transaction.description == "Test transaction"