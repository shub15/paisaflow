"""
Unit tests for Reserve Service.
Tests reserve allocation, withdrawal, target calculation, and recommendations.
"""
import pytest
from datetime import datetime
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.reserve_service import ReserveService
from app.models.reserve import Reserve, ReserveTransaction
from app.models.user import User
from app.models.prediction import Prediction
from app.schemas.reserve import ReserveAllocation, ReserveWithdrawal


@pytest.fixture
async def test_user(db_session: AsyncSession):
    """Create a test user"""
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


@pytest.fixture
async def test_prediction(db_session: AsyncSession, test_user: User):
    """Create a test prediction"""
    prediction = Prediction(
        user_id=test_user.id,
        prediction_month=12,
        prediction_year=2025,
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
class TestReserveService:
    """Test suite for Reserve Service"""
    
    async def test_get_or_create_reserve(self, db_session: AsyncSession, test_user: User):
        """Test creating a new reserve for a user"""
        service = ReserveService(db_session)
        
        # First call should create reserve
        reserve = await service.get_or_create_reserve(test_user.id)
        
        assert reserve is not None
        assert reserve.user_id == test_user.id
        assert reserve.total_balance == 0.0
        assert reserve.total_target == 0.0
        
        # Second call should return existing reserve
        reserve2 = await service.get_or_create_reserve(test_user.id)
        assert reserve.id == reserve2.id
    
    async def test_allocate_to_reserve(self, db_session: AsyncSession, test_user: User):
        """Test allocating funds to a reserve layer"""
        service = ReserveService(db_session)
        
        allocation = ReserveAllocation(
            layer="immediate_access",
            amount=5000.0,
            note="Test allocation"
        )
        
        result = await service.allocate_to_reserve(test_user.id, allocation)
        
        assert result['total_balance'] == 5000.0
        assert len(result['layers']) == 4
        
        # Check immediate access layer
        immediate_layer = next(l for l in result['layers'] if l['layer'] == 'immediate_access')
        assert immediate_layer['balance'] == 5000.0
    
    async def test_allocate_invalid_layer(self, db_session: AsyncSession, test_user: User):
        """Test allocating to invalid layer raises error"""
        service = ReserveService(db_session)
        
        allocation = ReserveAllocation(
            layer="invalid_layer",
            amount=1000.0
        )
        
        with pytest.raises(ValueError, match="Invalid layer"):
            await service.allocate_to_reserve(test_user.id, allocation)
    
    async def test_withdraw_from_reserve(self, db_session: AsyncSession, test_user: User):
        """Test withdrawing funds from reserve"""
        service = ReserveService(db_session)
        
        # First allocate
        allocation = ReserveAllocation(layer="immediate_access", amount=5000.0)
        await service.allocate_to_reserve(test_user.id, allocation)
        
        # Then withdraw
        withdrawal = ReserveWithdrawal(
            layer="immediate_access",
            amount=2000.0,
            reason="Emergency expense"
        )
        
        result = await service.withdraw_from_reserve(test_user.id, withdrawal)
        
        assert result['total_balance'] == 3000.0
        immediate_layer = next(l for l in result['layers'] if l['layer'] == 'immediate_access')
        assert immediate_layer['balance'] == 3000.0
    
    async def test_withdraw_insufficient_balance(self, db_session: AsyncSession, test_user: User):
        """Test withdrawing more than available raises error"""
        service = ReserveService(db_session)
        
        withdrawal = ReserveWithdrawal(
            layer="immediate_access",
            amount=10000.0,
            reason="Test"
        )
        
        with pytest.raises(ValueError, match="Insufficient balance"):
            await service.withdraw_from_reserve(test_user.id, withdrawal)
    
    async def test_calculate_reserve_targets(
        self,
        db_session: AsyncSession,
        test_user: User,
        test_prediction: Prediction
    ):
        """Test calculating reserve targets from prediction"""
        service = ReserveService(db_session)
        
        targets = await service.calculate_reserve_targets(test_user.id, test_prediction)
        
        # Immediate Access = 1 week of survival (survival_budget / 4)
        assert targets['immediate_access_target'] == pytest.approx(15000.0 / 4)
        
        # Short-Term Buffer = 3 weeks of survival (survival_budget * 3/4)
        assert targets['short_term_buffer_target'] == pytest.approx(15000.0 * 3 / 4)
        
        # Stability Fund = 2.5 months of comfortable
        assert targets['stability_fund_target'] == pytest.approx(25000.0 * 2.5)
        
        # Opportunity Fund = 10% of annual comfortable
        assert targets['opportunity_fund_target'] == pytest.approx(25000.0 * 12 * 0.1)
    
    async def test_recommend_allocation(self, db_session: AsyncSession, test_user: User):
        """Test allocation recommendations"""
        service = ReserveService(db_session)
        
        # Set some targets
        reserve = await service.get_or_create_reserve(test_user.id)
        reserve.immediate_access_target = 5000.0
        reserve.short_term_buffer_target = 10000.0
        reserve.stability_fund_target = 50000.0
        reserve.opportunity_fund_target = 30000.0
        await db_session.commit()
        
        # Get recommendations for 10000
        recommendations = await service.recommend_allocation(test_user.id, 10000.0)
        
        assert recommendations['available_amount'] == 10000.0
        assert 'recommendations' in recommendations
        assert 'priority_layer' in recommendations
        
        # Should prioritize immediate access first
        recs = recommendations['recommendations']
        assert recs['immediate_access'] == 5000.0  # Fill to target
        assert recs['short_term_buffer'] == 5000.0  # Rest goes here
    
    async def test_transaction_history(self, db_session: AsyncSession, test_user: User):
        """Test getting transaction history"""
        service = ReserveService(db_session)
        
        # Make some transactions
        await service.allocate_to_reserve(
            test_user.id,
            ReserveAllocation(layer="immediate_access", amount=5000.0)
        )
        await service.allocate_to_reserve(
            test_user.id,
            ReserveAllocation(layer="short_term_buffer", amount=3000.0)
        )
        
        # Get history
        history = await service.get_transaction_history(test_user.id)
        
        assert len(history) == 2
        assert all(t.transaction_type == "allocation" for t in history)
        assert sum(t.amount for t in history) == 8000.0
    
    async def test_layer_completion(self, db_session: AsyncSession, test_user: User):
        """Test layer completion status"""
        service = ReserveService(db_session)
        
        # Set targets
        reserve = await service.get_or_create_reserve(test_user.id)
        reserve.immediate_access_target = 5000.0
        reserve.immediate_access_balance = 5000.0  # Complete
        reserve.short_term_buffer_target = 10000.0
        reserve.short_term_buffer_balance = 3000.0  # Incomplete
        reserve.calculate_totals()
        await db_session.commit()
        
        status = await service.get_reserve_status(test_user.id)
        
        layers = status['layers']
        immediate = next(l for l in layers if l['layer'] == 'immediate_access')
        short_term = next(l for l in layers if l['layer'] == 'short_term_buffer')
        
        assert immediate['is_complete'] is True
        assert immediate['completion_percentage'] == 100.0
        assert short_term['is_complete'] is False
        assert short_term['completion_percentage'] == 30.0
