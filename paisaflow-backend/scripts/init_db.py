"""
Database initialization script.
Creates tables and optionally seeds initial data.
"""
import asyncio
import sys
import os

# Add the parent directory to the path so we can import app modules
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from sqlalchemy.ext.asyncio import create_async_engine
from app.database import Base
from app.config import get_settings
from app.models import *  # Import all models
from loguru import logger

settings = get_settings()


async def init_database():
    """Initialize database tables"""
    logger.info("Initializing database...")
    
    engine = create_async_engine(settings.DATABASE_URL_ASYNC)
    
    async with engine.begin() as conn:
        # Drop all tables (use with caution!)
        # await conn.run_sync(Base.metadata.drop_all)
        
        # Create all tables
        await conn.run_sync(Base.metadata.create_all)
    
    await engine.dispose()
    
    logger.info("✅ Database initialized successfully!")


if __name__ == "__main__":
    asyncio.run(init_database())
