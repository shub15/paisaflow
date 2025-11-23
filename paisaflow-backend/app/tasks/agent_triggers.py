"""
Enhanced Celery tasks for agent triggers.
Runs financial coaching agents periodically to provide proactive recommendations.
"""
from celery import shared_task
from sqlalchemy import select
from loguru import logger
from typing import List

from ..database import get_db_context
from ..models.user import User
from ..agents.shortfall_agent import ShortfallAgent
from ..agents.surplus_agent import SurplusAgent
from ..agents.pattern_agent import PatternAgent


@shared_task(name='app.tasks.agent_triggers.run_all_agents')
def run_all_agents():
    """
    Run all financial coaching agents for all active users.
    Scheduled to run every 6 hours.
    """
    logger.info("Starting scheduled agent run for all users")
    
    try:
        with get_db_context() as db:
            # Get all active users
            result = db.execute(select(User).where(User.is_active == True))
            users = result.scalars().all()
            
            logger.info(f"Running agents for {len(users)} active users")
            
            for user in users:
                try:
                    run_agents_for_user.delay(user.id)
                except Exception as e:
                    logger.error(f"Failed to queue agents for user {user.id}: {e}")
            
            logger.info(f"Queued agent tasks for {len(users)} users")
            return {"status": "success", "users_processed": len(users)}
            
    except Exception as e:
        logger.error(f"Error in run_all_agents: {e}")
        return {"status": "error", "message": str(e)}


@shared_task(name='app.tasks.agent_triggers.run_agents_for_user')
def run_agents_for_user(user_id: int):
    """
    Run all agents for a specific user.
    
    Args:
        user_id: User ID to run agents for
    """
    import asyncio
    return asyncio.run(_run_agents_for_user_async(user_id))


async def _run_agents_for_user_async(user_id: int):
    """Async implementation of agent execution for a user"""
    logger.info(f"Running agents for user {user_id}")
    
    try:
        with get_db_context() as db:
            # Get user
            result = await db.execute(select(User).where(User.id == user_id))
            user = result.scalar_one_or_none()
            
            if not user:
                logger.warning(f"User {user_id} not found")
                return {"status": "error", "message": "User not found"}
            
            if not user.is_active:
                logger.info(f"User {user_id} is inactive, skipping")
                return {"status": "skipped", "reason": "User inactive"}
            
            notifications_created = 0
            
            # Run Shortfall Agent
            try:
                shortfall_agent = ShortfallAgent(db)
                analysis = await shortfall_agent.analyze(user)
                if analysis:
                    notification = await shortfall_agent.trigger(user)
                    if notification:
                        notifications_created += 1
                        logger.info(f"Shortfall alert created for user {user_id}")
            except Exception as e:
                logger.error(f"Shortfall agent failed for user {user_id}: {e}")
            
            # Run Surplus Agent
            try:
                surplus_agent = SurplusAgent(db)
                analysis = await surplus_agent.analyze(user)
                if analysis:
                    notification = await surplus_agent.trigger(user)
                    if notification:
                        notifications_created += 1
                        logger.info(f"Surplus alert created for user {user_id}")
            except Exception as e:
                logger.error(f"Surplus agent failed for user {user_id}: {e}")
            
            # Run Pattern Agent
            try:
                pattern_agent = PatternAgent(db)
                analysis = await pattern_agent.analyze(user)
                if analysis:
                    notification = await pattern_agent.trigger(user)
                    if notification:
                        notifications_created += 1
                        logger.info(f"Pattern alert created for user {user_id}")
            except Exception as e:
                logger.error(f"Pattern agent failed for user {user_id}: {e}")
            
            logger.info(f"Completed agent run for user {user_id}. Created {notifications_created} notifications")
            
            return {
                "status": "success",
                "user_id": user_id,
                "notifications_created": notifications_created
            }
            
    except Exception as e:
        logger.error(f"Error running agents for user {user_id}: {e}")
        return {"status": "error", "user_id": user_id, "message": str(e)}


@shared_task(name='app.tasks.agent_triggers.update_budget_tiers')
def update_budget_tiers():
    """
    Update budget tiers for all users based on current month transactions.
    Runs daily at midnight.
    """
    import asyncio
    return asyncio.run(_update_budget_tiers_async())


async def _update_budget_tiers_async():
    """Async implementation of budget tier updates"""
    logger.info("Starting daily budget tier update")
    
    try:
        from ..services.budget_tier_service import BudgetTierService
        
        with get_db_context() as db:
            # Get all active users
            result = await db.execute(select(User).where(User.is_active == True))
            users = result.scalars().all()
            
            updated_count = 0
            tier_changes = 0
            
            for user in users:
                try:
                    service = BudgetTierService(db)
                    tier_before = await service.get_current_tier_status(user.id)
                    old_tier = tier_before.get('current_tier')
                    
                    # Update tier from transactions
                    updated_tier = await service.update_tier_from_transactions(user.id)
                    new_tier = updated_tier.current_tier
                    
                    updated_count += 1
                    
                    if old_tier != new_tier:
                        tier_changes += 1
                        logger.info(f"User {user.id} tier changed: {old_tier} → {new_tier}")
                        
                except Exception as e:
                    logger.error(f"Failed to update tier for user {user.id}: {e}")
            
            logger.info(f"Budget tier update complete. Updated: {updated_count}, Changes: {tier_changes}")
            
            return {
                "status": "success",
                "users_updated": updated_count,
                "tier_changes": tier_changes
            }
            
    except Exception as e:
        logger.error(f"Error in update_budget_tiers: {e}")
        return {"status": "error", "message": str(e)}


@shared_task(name='app.tasks.agent_triggers.calculate_reserve_targets')
def calculate_reserve_targets():
    """
    Recalculate reserve targets for users with new predictions.
    Runs weekly on Sundays.
    """
    import asyncio
    return asyncio.run(_calculate_reserve_targets_async())


async def _calculate_reserve_targets_async():
    """Async implementation of reserve target calculation"""
    logger.info("Starting weekly reserve target calculation")
    
    try:
        from ..services.reserve_service import ReserveService
        from ..models.prediction import Prediction
        from datetime import datetime, timedelta
        
        with get_db_context() as db:
            # Get predictions from last week
            week_ago = datetime.now() - timedelta(days=7)
            result = await db.execute(
                select(Prediction)
                .where(Prediction.created_at >= week_ago)
                .order_by(Prediction.user_id, Prediction.created_at.desc())
            )
            predictions = result.scalars().all()
            
            # Group by user (get latest prediction per user)
            user_predictions = {}
            for pred in predictions:
                if pred.user_id not in user_predictions:
                    user_predictions[pred.user_id] = pred
            
            updated_count = 0
            
            for user_id, prediction in user_predictions.items():
                try:
                    service = ReserveService(db)
                    targets = await service.calculate_reserve_targets(user_id, prediction)
                    updated_count += 1
                    logger.info(f"Updated reserve targets for user {user_id}")
                except Exception as e:
                    logger.error(f"Failed to update reserve targets for user {user_id}: {e}")
            
            logger.info(f"Reserve target calculation complete. Updated: {updated_count} users")
            
            return {
                "status": "success",
                "users_updated": updated_count
            }
            
    except Exception as e:
        logger.error(f"Error in calculate_reserve_targets: {e}")
        return {"status": "error", "message": str(e)}
