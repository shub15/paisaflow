"""
Simple test to verify database setup works
"""
import pytest
import pytest_asyncio
from sqlalchemy import text

@pytest.mark.asyncio
async def test_database_setup(db_session):
    """Test that database tables are created"""
    # Try to query the users table
    result = await db_session.execute(text("SELECT name FROM sqlite_master WHERE type='table'"))
    tables = [row[0] for row in result.fetchall()]
    
    print(f"\nTables created: {tables}")
    
    # Check if users table exists
    assert 'users' in tables, f"Users table not found. Available tables: {tables}"
    assert 'transactions' in tables
    assert 'predictions' in tables
    assert 'reserves' in tables
    assert 'budget_tiers' in tables
