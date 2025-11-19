# app/tasks/sms_tasks.py
from .celery_app import celery_app
from pymongo import MongoClient
from app.services.sms_service import SMSParserService
from ..services.transaction_service import TransactionService
from ..database import SessionLocal
import os
from loguru import logger
from bson import ObjectId

# Use shared_task so it attaches to the main celery app
MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017")
mongo_client = MongoClient(MONGO_URI)
db = mongo_client.paisaflow

@celery_app.task(bind=True, max_retries=3, name='app.tasks.sms_tasks.process_raw_sms')
def process_raw_sms(self, raw_sms_id: str):
    try:
        raw_doc = db.raw_sms.find_one({"_id": ObjectId(raw_sms_id)})
        if not raw_doc:
            logger.warning("raw sms not found")
            return

        parser = SMSParserService()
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
            with SessionLocal() as db_session:
                TransactionService.create_transaction_sync(parse_output, user_id=raw_doc["user_id"], db=db_session)

    except Exception as exc:
        logger.exception("Error processing raw sms")
        raise self.retry(exc=exc, countdown=30)
