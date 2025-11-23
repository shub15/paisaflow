"""
Reserve Service - Manages four-layer emergency fund system.
Handles reserve allocations, withdrawals, and recommendations.
"""
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import Optional, Dict
from datetime import datetime
from loguru import logger

from ..models.reserve import Reserve, ReserveTransaction
from ..models.prediction import Prediction
from ..models.user import User
from ..schemas.reserve import (
    ReserveStatus,
    ReserveAllocation,
    ReserveWithdrawal,
    ReserveRecommendation
)


class ReserveService:
    """Service for managing user reserves"""
    
    def __init__(self, db: AsyncSession):
        self.db = db
    
    async def get_or_create_reserve(self, user_id: int) -> Reserve:
        """
        Get existing reserve or create new one for user.
        
        Args:
            user_id: User ID
            
        Returns:
            Reserve object
        """
        result = await self.db.execute(
            select(Reserve).where(Reserve.user_id == user_id)
        )
        reserve = result.scalar_one_or_none()
        
        if not reserve:
            reserve = Reserve(user_id=user_id)
            self.db.add(reserve)
            await self.db.commit()
            await self.db.refresh(reserve)
            logger.info(f"Created new reserve for user {user_id}")
        
        return reserve
    
    async def get_reserve_status(self, user_id: int) -> Dict:
        """
        Get complete reserve status for user.
        
        Args:
            user_id: User ID
            
        Returns:
            Dict with reserve status and layer details
        """
        reserve = await self.get_or_create_reserve(user_id)
        reserve.calculate_totals()
        await self.db.commit()
        
        # Get status for each layer
        layers = ['immediate_access', 'short_term_buffer', 'stability_fund', 'opportunity_fund']
        layer_statuses = [reserve.get_layer_status(layer) for layer in layers]
        
        return {
            'total_balance': reserve.total_balance,
            'total_target': reserve.total_target,
            'completion_percentage': reserve.completion_percentage,
            'layers': layer_statuses,
            'last_allocation_date': reserve.last_allocation_date,
            'last_withdrawal_date': reserve.last_withdrawal_date
        }
    
    async def allocate_to_reserve(
        self,
        user_id: int,
        allocation: ReserveAllocation
    ) -> Dict:
        """
        Allocate funds to a reserve layer.
        
        Args:
            user_id: User ID
            allocation: Allocation details
            
        Returns:
            Updated reserve status
        """
        reserve = await self.get_or_create_reserve(user_id)
        
        # Validate layer
        valid_layers = ['immediate_access', 'short_term_buffer', 'stability_fund', 'opportunity_fund']
        if allocation.layer not in valid_layers:
            raise ValueError(f"Invalid layer: {allocation.layer}. Must be one of {valid_layers}")
        
        # Update balance
        current_balance = getattr(reserve, f"{allocation.layer}_balance")
        new_balance = current_balance + allocation.amount
        setattr(reserve, f"{allocation.layer}_balance", new_balance)
        
        # Update metadata
        reserve.last_allocation_date = datetime.now()
        reserve.calculate_totals()
        
        # Create transaction record
        transaction = ReserveTransaction(
            reserve_id=reserve.id,
            user_id=user_id,
            transaction_type="allocation",
            layer=allocation.layer,
            amount=allocation.amount,
            note=allocation.note,
            balance_after=new_balance
        )
        self.db.add(transaction)
        
        await self.db.commit()
        await self.db.refresh(reserve)
        
        logger.info(f"Allocated {allocation.amount} to {allocation.layer} for user {user_id}")
        
        return await self.get_reserve_status(user_id)
    
    async def withdraw_from_reserve(
        self,
        user_id: int,
        withdrawal: ReserveWithdrawal
    ) -> Dict:
        """
        Withdraw funds from a reserve layer.
        
        Args:
            user_id: User ID
            withdrawal: Withdrawal details
            
        Returns:
            Updated reserve status
        """
        reserve = await self.get_or_create_reserve(user_id)
        
        # Validate layer
        valid_layers = ['immediate_access', 'short_term_buffer', 'stability_fund', 'opportunity_fund']
        if withdrawal.layer not in valid_layers:
            raise ValueError(f"Invalid layer: {withdrawal.layer}")
        
        # Check sufficient balance
        current_balance = getattr(reserve, f"{withdrawal.layer}_balance")
        if current_balance < withdrawal.amount:
            raise ValueError(f"Insufficient balance in {withdrawal.layer}. Available: {current_balance}")
        
        # Update balance
        new_balance = current_balance - withdrawal.amount
        setattr(reserve, f"{withdrawal.layer}_balance", new_balance)
        
        # Update metadata
        reserve.last_withdrawal_date = datetime.now()
        reserve.calculate_totals()
        
        # Create transaction record
        transaction = ReserveTransaction(
            reserve_id=reserve.id,
            user_id=user_id,
            transaction_type="withdrawal",
            layer=withdrawal.layer,
            amount=withdrawal.amount,
            reason=withdrawal.reason,
            note=withdrawal.note,
            balance_after=new_balance
        )
        self.db.add(transaction)
        
        await self.db.commit()
        await self.db.refresh(reserve)
        
        logger.info(f"Withdrew {withdrawal.amount} from {withdrawal.layer} for user {user_id}")
        
        return await self.get_reserve_status(user_id)
    
    async def calculate_reserve_targets(
        self,
        user_id: int,
        prediction: Prediction
    ) -> Dict:
        """
        Calculate reserve targets based on income prediction.
        
        Args:
            user_id: User ID
            prediction: Latest income prediction
            
        Returns:
            Dict with calculated targets
        """
        # Layer 1: Immediate Access = 1 week of survival budget
        immediate_access_target = (prediction.survival_budget / 4)
        
        # Layer 2: Short-Term Buffer = 3 weeks of survival budget
        short_term_buffer_target = (prediction.survival_budget * 3 / 4)
        
        # Layer 3: Stability Fund = 2.5 months of comfortable budget
        stability_fund_target = prediction.comfortable_budget * 2.5
        
        # Layer 4: Opportunity Fund = 10% of annual comfortable budget
        opportunity_fund_target = prediction.comfortable_budget * 12 * 0.1
        
        targets = {
            'immediate_access_target': immediate_access_target,
            'short_term_buffer_target': short_term_buffer_target,
            'stability_fund_target': stability_fund_target,
            'opportunity_fund_target': opportunity_fund_target,
            'total_target': sum([
                immediate_access_target,
                short_term_buffer_target,
                stability_fund_target,
                opportunity_fund_target
            ])
        }
        
        # Update reserve targets
        reserve = await self.get_or_create_reserve(user_id)
        reserve.immediate_access_target = immediate_access_target
        reserve.short_term_buffer_target = short_term_buffer_target
        reserve.stability_fund_target = stability_fund_target
        reserve.opportunity_fund_target = opportunity_fund_target
        reserve.calculate_totals()
        
        await self.db.commit()
        
        logger.info(f"Updated reserve targets for user {user_id}")
        
        return targets
    
    async def recommend_allocation(
        self,
        user_id: int,
        available_amount: float
    ) -> Dict:
        """
        Recommend optimal reserve allocation for available funds.
        
        Args:
            user_id: User ID
            available_amount: Amount available to allocate
            
        Returns:
            Allocation recommendations
        """
        reserve = await self.get_or_create_reserve(user_id)
        
        recommendations = {
            'immediate_access': 0.0,
            'short_term_buffer': 0.0,
            'stability_fund': 0.0,
            'opportunity_fund': 0.0
        }
        
        remaining = available_amount
        
        # Priority 1: Fill Immediate Access to target
        if reserve.immediate_access_balance < reserve.immediate_access_target:
            needed = reserve.immediate_access_target - reserve.immediate_access_balance
            allocate = min(needed, remaining)
            recommendations['immediate_access'] = allocate
            remaining -= allocate
        
        # Priority 2: Fill Short-Term Buffer to target
        if remaining > 0 and reserve.short_term_buffer_balance < reserve.short_term_buffer_target:
            needed = reserve.short_term_buffer_target - reserve.short_term_buffer_balance
            allocate = min(needed, remaining)
            recommendations['short_term_buffer'] = allocate
            remaining -= allocate
        
        # Priority 3: Fill Stability Fund to target
        if remaining > 0 and reserve.stability_fund_balance < reserve.stability_fund_target:
            needed = reserve.stability_fund_target - reserve.stability_fund_balance
            allocate = min(needed, remaining)
            recommendations['stability_fund'] = allocate
            remaining -= allocate
        
        # Priority 4: Allocate to Opportunity Fund
        if remaining > 0:
            recommendations['opportunity_fund'] = remaining
        
        # Determine priority layer
        priority_layer = next(
            (layer for layer, amount in recommendations.items() if amount > 0),
            'immediate_access'
        )
        
        # Generate rationale
        rationale = self._generate_allocation_rationale(reserve, recommendations, priority_layer)
        
        return {
            'available_amount': available_amount,
            'recommendations': recommendations,
            'rationale': rationale,
            'priority_layer': priority_layer
        }
    
    def _generate_allocation_rationale(
        self,
        reserve: Reserve,
        recommendations: Dict,
        priority_layer: str
    ) -> str:
        """Generate human-readable rationale for allocation"""
        layer_names = {
            'immediate_access': 'Immediate Access (1 week emergency)',
            'short_term_buffer': 'Short-Term Buffer (3 weeks emergency)',
            'stability_fund': 'Stability Fund (2-3 months)',
            'opportunity_fund': 'Opportunity Fund (growth & skills)'
        }
        
        if reserve.completion_percentage >= 100:
            return "🎉 Congratulations! All reserve layers are fully funded. Consider allocating to Opportunity Fund for growth."
        
        if recommendations[priority_layer] > 0:
            return f"💡 Priority: {layer_names[priority_layer]}. This layer provides essential financial security."
        
        return "Build your emergency fund layer by layer for maximum financial stability."
    
    async def get_transaction_history(
        self,
        user_id: int,
        layer: Optional[str] = None,
        limit: int = 50
    ) -> list:
        """
        Get reserve transaction history.
        
        Args:
            user_id: User ID
            layer: Optional layer filter
            limit: Maximum number of transactions
            
        Returns:
            List of transactions
        """
        query = select(ReserveTransaction).where(
            ReserveTransaction.user_id == user_id
        ).order_by(ReserveTransaction.transaction_date.desc()).limit(limit)
        
        if layer:
            query = query.where(ReserveTransaction.layer == layer)
        
        result = await self.db.execute(query)
        transactions = result.scalars().all()
        
        return transactions
