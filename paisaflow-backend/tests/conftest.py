"""
Test configuration and fixtures for pytest.
Provides database setup, test client, and common fixtures.
"""

import asyncio
import pytest
import pytest_asyncio
from typing import AsyncGenerator

from sqlalchemy.ext.asyncio import (
    AsyncSession,
    create_async_engine,
    async_sessionmaker
)
from sqlalchemy.pool import StaticPool
from httpx import AsyncClient

from app.main import app
from app.database import Base, get_db
from app.config import get_settings

# IMPORTANT: Load all models so Base.metadata can register them
from app.models import (
    User, Transaction, Prediction, Notification,
    Reserve, ReserveTransaction, BudgetTier, UserBehaviorLog
)

# Test database URL
TEST_DATABASE_URL = "sqlite+aiosqlite:///:memory:"

# Create test engine
test_engine = create_async_engine(
    TEST_DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,   # <-- important for in-memory DB
    echo=False
)

# Create test session factory
TestSessionLocal = async_sessionmaker(
    bind=test_engine,
    class_=AsyncSession,
    expire_on_commit=False
)


@pytest.fixture(scope="session")
def event_loop():
    """Create a new event loop for the entire test session."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest_asyncio.fixture(scope="function")
async def db_session() -> AsyncGenerator[AsyncSession, None]:
    """
    Provide a new database session per test.
    Tables are created before each test and dropped after.
    """
    # Create tables
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    # Provide session
    async with TestSessionLocal() as session:
        yield session

    # Drop tables
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest_asyncio.fixture
async def client(db_session: AsyncSession) -> AsyncGenerator[AsyncClient, None]:
    """
    Create a test client with overridden dependency providing test DB session.
    """
    async def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db

    async with AsyncClient(app=app, base_url="http://test") as ac:
        yield ac

    app.dependency_overrides.clear()


@pytest.fixture
def test_settings():
    """Provide test settings."""
    return get_settings()


# ---------------------------------------------------------
# Additional sample fixtures
# ---------------------------------------------------------

@pytest_asyncio.fixture
async def test_user(db_session: AsyncSession):
    from app.models.user import User

    user = User(
        email="test@example.com",
        hashed_password="hashed",
        full_name="Test User",
        is_active=True
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


@pytest_asyncio.fixture
async def test_prediction(db_session: AsyncSession, test_user):
    from app.models.prediction import Prediction
    from datetime import datetime

    now = datetime.now()
    prediction = Prediction(
        user_id=test_user.id,
        prediction_month=now.month,
        prediction_year=now.year,
        p10_income=15000.0,
        p50_income=25000.0,
        p90_income=35000.0,
        survival_budget=15000.0,
        comfortable_budget=25000.0,
        surplus_budget=35000.0,
        model_version="v1.0"
    )
    db_session.add(prediction)
    await db_session.commit()
    await db_session.refresh(prediction)
    return prediction


@pytest_asyncio.fixture
async def test_reserve(db_session: AsyncSession, test_user):
    from app.models.reserve import Reserve

    reserve = Reserve(
        user_id=test_user.id,
        immediate_access_balance=5000.0,
        immediate_access_target=7000.0,
        short_term_buffer_balance=3000.0,
        short_term_buffer_target=15000.0,
        stability_fund_balance=0.0,
        stability_fund_target=50000.0,
        opportunity_fund_balance=0.0,
        opportunity_fund_target=30000.0
    )
    reserve.calculate_totals()

    db_session.add(reserve)
    await db_session.commit()
    await db_session.refresh(reserve)
    return reserve


@pytest_asyncio.fixture
async def test_budget_tier(db_session: AsyncSession, test_user):
    from app.models.budget_tier import BudgetTier
    from datetime import datetime

    now = datetime.now()
    tier = BudgetTier(
        user_id=test_user.id,
        month=now.month,
        year=now.year,
        survival_budget=15000.0,
        comfortable_budget=25000.0,
        surplus_budget=35000.0,
        current_tier='comfortable',
        month_to_date_income=25000.0,
        month_to_date_expenses=15000.0,
        net_income=10000.0
    )

    db_session.add(tier)
    await db_session.commit()
    await db_session.refresh(tier)
    return tier


# ---------------------------------------------------------
# Pytest Marker Config
# ---------------------------------------------------------

# Markers for different test categories
def pytest_configure(config):
    config.addinivalue_line("markers", "unit: Unit tests for individual components")
    config.addinivalue_line("markers", "integration: Integration tests for multiple components")
    config.addinivalue_line("markers", "api: API endpoint tests")
    config.addinivalue_line("markers", "slow: Tests that take a long time to run")
