"""
Background tasks for triggering financial coaching agents.
"""
from sqlalchemy import select
from loguru import logger

from .celery_app import celery_app
from ..database import AsyncSessionLocal
from ..models.user import User
from ..agents.shortfall_agent import ShortfallAgent
from ..agents.surplus_agent import SurplusAgent
from ..agents.pattern_agent import PatternAgent


@celery_app.task(name='app.tasks.agent_triggers.run_all_agents')
def run_all_agents():
    """
    Run all financial coaching agents for all active users.
    This is a scheduled task that runs periodically.
    """
    import asyncio
    asyncio.run(_run_all_agents_async())


async def _run_all_agents_async():
    """Async implementation of agent execution"""
    async with AsyncSessionLocal() as db:
        try:
            # Get all active users
            result = await db.execute(
                select(User).where(User.is_active == True)
            )
            users = result.scalars().all()
            
            logger.info(f"Running agents for {len(users)} users")
            
            total_notifications = 0
            
            for user in users:
                # Run each agent
                agents = [
                    ShortfallAgent(db),
                    SurplusAgent(db),
                    PatternAgent(db)
                ]
                
                for agent in agents:
                    try:
                        triggered = await agent.trigger(user)
                        if triggered:
                            total_notifications += 1
                    except Exception as e:
                        logger.error(f"Agent {agent.agent_name} failed for user {user.id}: {str(e)}")
            
            logger.info(f"Agent run completed. {total_notifications} notifications sent.")
        
        except Exception as e:
            logger.error(f"Agent execution failed: {str(e)}")
