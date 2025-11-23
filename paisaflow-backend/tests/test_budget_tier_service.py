"""
Unit tests for Budget Tier Service.
Tests tier calculation, expense checking, forecasting, and analytics.
"""
import pytest
from datetime import datetime
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.budget_tier_service import BudgetTierService
from app.models.budget_tier import BudgetTier, BudgetTierEnum
from app.models.user import User
from app.models.transaction import Transaction, TransactionType, TransactionCategory
from app.models.prediction import Prediction
from app.schemas.budget_tier import ExpenseCheck


@pytest.fixture
async def test_user(db_session: AsyncSession):
    """Create a test user"""
    user = User(
        email="tier@example.com",
        hashed_password="hashed",
        full_name="Tier Test User",
        is_active=True
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


@pytest.fixture
async def test_transactions(db_session: AsyncSession, test_user: User):
    """Create test transactions for current month"""
    now = datetime.now()
    
    # Income transactions
    income1 = Transaction(
        user_id=test_user.id,
        amount=15000.0,
        transaction_type=TransactionType.INCOME,
        category=TransactionCategory.GIG_WORK,
        transaction_date=now.replace(day=5)
    )
    income2 = Transaction(
        user_id=test_user.id,
        amount=10000.0,
        transaction_type=TransactionType.INCOME,
        category=TransactionCategory.FREELANCE,
        transaction_date=now.replace(day=15)
    )
    
    # Expense transactions
    expense1 = Transaction(
        user_id=test_user.id,
        amount=8000.0,
        transaction_type=TransactionType.EXPENSE,
        category=TransactionCategory.RENT,
        transaction_date=now.replace(day=10)
    )
    expense2 = Transaction(
        user_id=test_user.id,
        amount=5000.0,
        transaction_type=TransactionType.EXPENSE,
        category=TransactionCategory.FOOD,
        transaction_date=now.replace(day=20)
    )
    
    db_session.add_all([income1, income2, expense1, expense2])
    await db_session.commit()
    
    return [income1, income2, expense1, expense2]


@pytest.fixture
async def test_prediction(db_session: AsyncSession, test_user: User):
    """Create a test prediction"""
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


@pytest.mark.asyncio
class TestBudgetTierService:
    """Test suite for Budget Tier Service"""
    
    async def test_get_or_create_current_tier(
        self,
        db_session: AsyncSession,
        test_user: User,
        test_prediction: Prediction
    ):
        """Test creating budget tier for current month"""
        service = BudgetTierService(db_session)
        
        tier = await service.get_or_create_current_tier(test_user.id)
        
        assert tier is not None
        assert tier.user_id == test_user.id
        assert tier.month == datetime.now().month
        assert tier.year == datetime.now().year
        assert tier.survival_budget == 15000.0
        assert tier.comfortable_budget == 25000.0
        assert tier.surplus_budget == 35000.0
    
    async def test_update_tier_from_transactions(
        self,
        db_session: AsyncSession,
        test_user: User,
        test_transactions: list,
        test_prediction: Prediction
    ):
        """Test updating tier based on transactions"""
        service = BudgetTierService(db_session)
        
        tier = await service.update_tier_from_transactions(test_user.id)
        
        # Total income: 15000 + 10000 = 25000
        # Total expenses: 8000 + 5000 = 13000
        assert tier.month_to_date_income == 25000.0
        assert tier.month_to_date_expenses == 13000.0
        assert tier.net_income == 12000.0
        
        # With 25000 income and comfortable budget of 25000, should be comfortable tier
        assert tier.current_tier == BudgetTierEnum.COMFORTABLE.value
    
    async def test_tier_determination(
        self,
        db_session: AsyncSession,
        test_user: User,
        test_prediction: Prediction
    ):
        """Test tier determination logic"""
        service = BudgetTierService(db_session)
        tier = await service.get_or_create_current_tier(test_user.id)
        
        # Test survival tier (income < comfortable budget)
        tier.month_to_date_income = 18000.0
        assert tier.determine_current_tier() == BudgetTierEnum.SURVIVAL.value
        
        # Test comfortable tier (comfortable <= income < surplus)
        tier.month_to_date_income = 28000.0
        assert tier.determine_current_tier() == BudgetTierEnum.COMFORTABLE.value
        
        # Test surplus tier (income >= surplus)
        tier.month_to_date_income = 40000.0
        assert tier.determine_current_tier() == BudgetTierEnum.SURPLUS.value
    
    async def test_check_expense_impact(
        self,
        db_session: AsyncSession,
        test_user: User,
        test_transactions: list,
        test_prediction: Prediction
    ):
        """Test checking expense impact"""
        service = BudgetTierService(db_session)
        
        # Update tier first
        await service.update_tier_from_transactions(test_user.id)
        
        # Check small expense (affordable)
        expense_check = ExpenseCheck(amount=1000.0, category="food")
        result = await service.check_expense_impact(test_user.id, expense_check)
        
        assert result.is_affordable is True
        assert result.tier_will_change is False
        assert result.current_tier == BudgetTierEnum.COMFORTABLE.value
        
        # Check large expense (may not be affordable)
        large_expense = ExpenseCheck(amount=15000.0)
        result = await service.check_expense_impact(test_user.id, large_expense)
        
        assert result.impact_percentage > 50  # More than 50% of income
    
    async def test_spending_limit_calculation(
        self,
        db_session: AsyncSession,
        test_user: User,
        test_transactions: list,
        test_prediction: Prediction
    ):
        """Test spending limit calculation"""
        service = BudgetTierService(db_session)
        tier = await service.update_tier_from_transactions(test_user.id)
        
        # Calculate limits
        days_remaining = 10
        remaining_budget, daily_limit = tier.calculate_spending_limit(days_remaining)
        
        assert remaining_budget > 0
        assert daily_limit > 0
        assert daily_limit == remaining_budget / days_remaining
    
    async def test_tier_change_tracking(
        self,
        db_session: AsyncSession,
        test_user: User,
        test_prediction: Prediction
    ):
        """Test tier change tracking"""
        service = BudgetTierService(db_session)
        tier = await service.get_or_create_current_tier(test_user.id)
        
        # Initially survival
        tier.month_to_date_income = 18000.0
        tier.current_tier = tier.determine_current_tier()
        assert tier.current_tier == BudgetTierEnum.SURVIVAL.value
        assert tier.tier_change_count == 0
        
        # Change to comfortable
        tier.month_to_date_income = 28000.0
        new_tier = tier.determine_current_tier()
        
        if tier.current_tier != new_tier:
            tier.previous_tier = tier.current_tier
            tier.current_tier = new_tier
            tier.tier_change_count += 1
        
        assert tier.current_tier == BudgetTierEnum.COMFORTABLE.value
        assert tier.previous_tier == BudgetTierEnum.SURVIVAL.value
        assert tier.tier_change_count == 1
    
    async def test_get_tier_forecast(
        self,
        db_session: AsyncSession,
        test_user: User,
        test_prediction: Prediction
    ):
        """Test tier forecasting"""
        service = BudgetTierService(db_session)
        
        forecasts = await service.get_tier_forecast(test_user.id, months_ahead=3)
        
        assert len(forecasts) <= 3
        for forecast in forecasts:
            assert forecast.predicted_tier in ['survival', 'comfortable', 'surplus']
            assert 0 <= forecast.confidence <= 1
    
    async def test_get_tier_history(
        self,
        db_session: AsyncSession,
        test_user: User,
        test_transactions: list,
        test_prediction: Prediction
    ):
        """Test getting tier history"""
        service = BudgetTierService(db_session)
        
        # Update tier to create history
        await service.update_tier_from_transactions(test_user.id)
        
        history = await service.get_tier_history(test_user.id, months_back=6)
        
        assert isinstance(history, list)
        if history:
            assert 'month' in history[0]
            assert 'year' in history[0]
            assert 'tier' in history[0]
            assert 'total_income' in history[0]
            assert 'savings_rate' in history[0]
    
    async def test_expense_affordability_thresholds(
        self,
        db_session: AsyncSession,
        test_user: User,
        test_transactions: list,
        test_prediction: Prediction
    ):
        """Test expense affordability thresholds"""
        service = BudgetTierService(db_session)
        await service.update_tier_from_transactions(test_user.id)
        
        # Income: 25000, Expenses: 13000, Available: 12000
        # Safe limit: 90% of income = 22500, already spent 13000, so 9500 available
        
        # Affordable expense
        result = await service.check_expense_impact(
            test_user.id,
            ExpenseCheck(amount=5000.0)
        )
        assert result.is_affordable is True
        
        # Borderline expense
        result = await service.check_expense_impact(
            test_user.id,
            ExpenseCheck(amount=9000.0)
        )
        # Should still be affordable but close to limit
        assert result.remaining_budget > 0
