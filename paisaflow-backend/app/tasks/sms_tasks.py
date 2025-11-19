# app/tasks/sms_tasks.py
from celery import Celery
from motor.motor_asyncio import AsyncIOMotorClient
from app.services.sms_parser_improved import ImprovedSMSParser
from ..services.transaction_service import TransactionService
from ..database import get_db as get_db_session  # async session factory or sync depending
import os
from loguru import logger

celery = Celery('sms_tasks', broker=os.getenv("REDIS_URL", "redis://localhost:6379/0"))

MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017")
mongo_client = AsyncIOMotorClient(MONGO_URI)
db = mongo_client.paisaflow

@celery.task(bind=True, max_retries=3)
def process_raw_sms(self, raw_sms_id: str):
    try:
        raw_doc = db.raw_sms.find_one({"_id": ObjectId(raw_sms_id)})
        if not raw_doc:
            logger.warning("raw sms not found")
            return

        parser = ImprovedSMSParser()
        parse_output = parser.parse_sms(raw_doc["sms_text"], sender=raw_doc.get("sender"))
        
        # update raw doc with parse result and mark attempted
        db.raw_sms.update_one(
            {"_id": raw_doc["_id"]},
            {"$set": {"parse_attempts": raw_doc.get("parse_attempts", 0) + 1,
                      "parse_result": parse_output,
                      "parsed": bool(parse_output and parse_output.get("amount"))}}
        )

        # if parsed, save to SQL using TransactionService
        if parse_output and parse_output.get("amount"):
            # obtain a DB session (sync or async), convert parse_output to TransactionCreate
            with get_db_session() as db_session:
                TransactionService.create_transaction_sync(parse_output, user_id=raw_doc["user_id"], db=db_session)

    except Exception as exc:
        logger.exception("Error processing raw sms")
        raise self.retry(exc=exc, countdown=30)
