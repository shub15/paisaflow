"""
Unit tests for Financial Coaching Agents.
Tests Shortfall and Surplus agents with reserve and tier integration.
"""
import pytest
from datetime import datetime, timedelta
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.shortfall_agent import ShortfallAgent
from app.agents.surplus_agent import SurplusAgent
from app.models.user import User
from app.models.transaction import Transaction, TransactionType, TransactionCategory
from app.models.prediction import Prediction
from app.models.reserve import Reserve
from app.models.budget_tier import BudgetTier


@pytest.fixture
async def test_user(db_session: AsyncSession):
    """Create a test user"""
    user = User(
        email="agent@example.com",
        hashed_password="hashed",
        full_name="Agent Test User",
        is_active=True
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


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
    return prediction


@pytest.fixture
async def test_reserve(db_session: AsyncSession, test_user: User):
    """Create a test reserve"""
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
    return reserve


@pytest.fixture
async def test_budget_tier(db_session: AsyncSession, test_user: User):
    """Create a test budget tier"""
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
    return tier


@pytest.mark.asyncio
class TestShortfallAgent:
    """Test suite for Shortfall Agent"""
    
    async def test_no_shortfall_detected(
        self,
        db_session: AsyncSession,
        test_user: User,
        test_prediction: Prediction,
        test_reserve: Reserve,
        test_budget_tier: BudgetTier
    ):
        """Test when income is on track (no shortfall)"""
        # Create sufficient income transactions
        now = datetime.now()
        for i in range(5):
            transaction = Transaction(
                user_id=test_user.id,
                amount=5000.0,
                transaction_type=TransactionType.INCOME,
                category=TransactionCategory.GIG_WORK,
                transaction_date=now.replace(day=5+i*5)
            )
            db_session.add(transaction)
        await db_session.commit()
        
        agent = ShortfallAgent(db_session)
        analysis = await agent.analyze(test_user)
        
        # With 25000 income and comfortable budget of 25000, no shortfall
        assert analysis is None
    
    async def test_shortfall_detected_with_reserves(
        self,
        db_session: AsyncSession,
        test_user: User,
        test_prediction: Prediction,
        test_reserve: Reserve,
        test_budget_tier: BudgetTier
    ):
        """Test shortfall detection when reserves can cover"""
        # Create low income transactions
        now = datetime.now()
        transaction = Transaction(
            user_id=test_user.id,
            amount=10000.0,
            transaction_type=TransactionType.INCOME,
            category=TransactionCategory.GIG_WORK,
            transaction_date=now.replace(day=5)
        )
        db_session.add(transaction)
        await db_session.commit()
        
        agent = ShortfallAgent(db_session)
        analysis = await agent.analyze(test_user)
        
        assert analysis is not None
        assert 'shortfall_amount' in analysis
        assert analysis['can_cover_with_reserves'] is True
        assert analysis['available_reserves'] == 8000.0  # 5000 + 3000
        assert 'recommendations' in analysis
    
    async def test_shortfall_without_reserves(
        self,
        db_session: AsyncSession,
        test_user: User,
        test_prediction: Prediction,
        test_budget_tier: BudgetTier
    ):
        """Test shortfall when reserves insufficient"""
        # Create reserve with low balance
        reserve = Reserve(
            user_id=test_user.id,
            immediate_access_balance=1000.0,
            immediate_access_target=7000.0
        )
        reserve.calculate_totals()
        db_session.add(reserve)
        
        # Low income
        now = datetime.now()
        transaction = Transaction(
            user_id=test_user.id,
            amount=8000.0,
            transaction_type=TransactionType.INCOME,
            category=TransactionCategory.GIG_WORK,
            transaction_date=now.replace(day=5)
        )
        db_session.add(transaction)
        await db_session.commit()
        
        agent = ShortfallAgent(db_session)
        analysis = await agent.analyze(test_user)
        
        assert analysis is not None
        assert analysis['can_cover_with_reserves'] is False
        assert analysis['severity'] in ['moderate', 'severe']
    
    async def test_shortfall_recommendation_message(
        self,
        db_session: AsyncSession,
        test_user: User,
        test_prediction: Prediction,
        test_reserve: Reserve,
        test_budget_tier: BudgetTier
    ):
        """Test shortfall recommendation message generation"""
        # Create shortfall scenario
        now = datetime.now()
        transaction = Transaction(
            user_id=test_user.id,
            amount=12000.0,
            transaction_type=TransactionType.INCOME,
            category=TransactionCategory.GIG_WORK,
            transaction_date=now.replace(day=5)
        )
        db_session.add(transaction)
        await db_session.commit()
        
        agent = ShortfallAgent(db_session)
        analysis = await agent.analyze(test_user)
        
        if analysis:
            message = await agent.generate_recommendation(analysis)
            
            assert isinstance(message, str)
            assert 'Shortfall' in message or 'shortfall' in message
            assert '₹' in message  # Contains currency
            assert 'days remaining' in message.lower()


@pytest.mark.asyncio
class TestSurplusAgent:
    """Test suite for Surplus Agent"""
    
    async def test_surplus_detected(
        self,
        db_session: AsyncSession,
        test_user: User,
        test_prediction: Prediction,
        test_reserve: Reserve,
        test_budget_tier: BudgetTier
    ):
        """Test surplus detection with high income"""
        # Create high income transactions
        now = datetime.now()
        for i in range(4):
            transaction = Transaction(
                user_id=test_user.id,
                amount=10000.0,
                transaction_type=TransactionType.INCOME,
                category=TransactionCategory.GIG_WORK,
                transaction_date=now.replace(day=5+i*5)
            )
            db_session.add(transaction)
        
        # Low expenses
        expense = Transaction(
            user_id=test_user.id,
            amount=15000.0,
            transaction_type=TransactionType.EXPENSE,
            category=TransactionCategory.RENT,
            transaction_date=now.replace(day=10)
        )
        db_session.add(expense)
        await db_session.commit()
        
        agent = SurplusAgent(db_session)
        analysis = await agent.analyze(test_user)
        
        assert analysis is not None
        assert analysis['surplus_amount'] > 0
        assert 'allocation_recommendations' in analysis
        assert analysis['savings_rate'] > 0
    
    async def test_no_surplus_detected(
        self,
        db_session: AsyncSession,
        test_user: User,
        test_prediction: Prediction,
        test_reserve: Reserve,
        test_budget_tier: BudgetTier
    ):
        """Test when no surplus (expenses equal income)"""
        now = datetime.now()
        
        # Income
        income = Transaction(
            user_id=test_user.id,
            amount=20000.0,
            transaction_type=TransactionType.INCOME,
            category=TransactionCategory.GIG_WORK,
            transaction_date=now.replace(day=5)
        )
        
        # Equal expenses
        expense = Transaction(
            user_id=test_user.id,
            amount=20000.0,
            transaction_type=TransactionType.EXPENSE,
            category=TransactionCategory.RENT,
            transaction_date=now.replace(day=10)
        )
        
        db_session.add_all([income, expense])
        await db_session.commit()
        
        agent = SurplusAgent(db_session)
        analysis = await agent.analyze(test_user)
        
        assert analysis is None  # No surplus
    
    async def test_surplus_allocation_recommendations(
        self,
        db_session: AsyncSession,
        test_user: User,
        test_prediction: Prediction,
        test_reserve: Reserve,
        test_budget_tier: BudgetTier
    ):
        """Test surplus allocation recommendations"""
        # Create surplus scenario
        now = datetime.now()
        income = Transaction(
            user_id=test_user.id,
            amount=40000.0,
            transaction_type=TransactionType.INCOME,
            category=TransactionCategory.GIG_WORK,
            transaction_date=now.replace(day=5)
        )
        expense = Transaction(
            user_id=test_user.id,
            amount=20000.0,
            transaction_type=TransactionType.EXPENSE,
            category=TransactionCategory.RENT,
            transaction_date=now.replace(day=10)
        )
        db_session.add_all([income, expense])
        await db_session.commit()
        
        agent = SurplusAgent(db_session)
        analysis = await agent.analyze(test_user)
        
        assert analysis is not None
        assert analysis['surplus_amount'] == 20000.0
        
        recs = analysis['allocation_recommendations']
        assert 'recommendations' in recs
        assert 'priority_layer' in recs
        assert sum(recs['recommendations'].values()) == 20000.0
    
    async def test_surplus_message_generation(
        self,
        db_session: AsyncSession,
        test_user: User,
        test_prediction: Prediction,
        test_reserve: Reserve,
        test_budget_tier: BudgetTier
    ):
        """Test surplus recommendation message"""
        # Create surplus
        now = datetime.now()
        income = Transaction(
            user_id=test_user.id,
            amount=40000.0,
            transaction_type=TransactionType.INCOME,
            category=TransactionCategory.GIG_WORK,
            transaction_date=now.replace(day=5)
        )
        expense = Transaction(
            user_id=test_user.id,
            amount=25000.0,
            transaction_type=TransactionType.EXPENSE,
            category=TransactionCategory.RENT,
            transaction_date=now.replace(day=10)
        )
        db_session.add_all([income, expense])
        await db_session.commit()
        
        agent = SurplusAgent(db_session)
        analysis = await agent.analyze(test_user)
        
        if analysis:
            message = await agent.generate_recommendation(analysis)
            
            assert isinstance(message, str)
            assert 'Surplus' in message or 'surplus' in message
            assert 'Congratulations' in message or 'congratulations' in message.lower()
            assert '₹' in message
            assert 'Reserve' in message or 'reserve' in message
