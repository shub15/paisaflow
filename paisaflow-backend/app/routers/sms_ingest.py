# app/routers/sms_ingest.py
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from typing import List, Optional
from motor.motor_asyncio import AsyncIOMotorClient
from datetime import datetime
from ..utils.security import get_current_active_user
from ..models.user import User
from loguru import logger
import os

router = APIRouter(prefix="/sms", tags=["SMS Ingest"])

# Pydantic schemas
class RawSMSIn(BaseModel):
    sms_text: str
    sender: Optional[str] = None
    received_at: Optional[datetime] = None

class BulkRawSMSIn(BaseModel):
    messages: List[RawSMSIn]
    
class FeedbackIn(BaseModel):
    corrected_amount: Optional[float]
    corrected_type: Optional[str]
    corrected_category: Optional[str]
    notes: Optional[str]

# get motor client (example)
def get_mongo_client():
    mongo_uri = os.getenv("MONGO_URI", "mongodb://localhost:27017")
    return AsyncIOMotorClient(mongo_uri)

@router.post("/raw", status_code=201)
async def ingest_sms(
    payload: RawSMSIn,
    current_user: User = Depends(get_current_active_user),
    mongo_client: AsyncIOMotorClient = Depends(get_mongo_client)
):
    db = mongo_client.paisaflow
    doc = {
        "user_id": str(current_user.id),
        "sms_text": payload.sms_text,
        "sender": payload.sender,
        "received_at": payload.received_at,
        "ingested_at": datetime.utcnow(),
        "parsed": False,
        "parse_attempts": 0,
        "parse_result": None,
        "feedback": None,
    }
    result = await db.raw_sms.insert_one(doc)
    logger.info(f"Saved raw sms {result.inserted_id} for user {current_user.id}")
    # Optionally push a processing task (Celery) or let the worker poll Mongo
    return {"id": str(result.inserted_id), "message": "SMS saved for processing"}

@router.post("/raw/bulk", status_code=201)
async def ingest_bulk_sms(
    payload: BulkRawSMSIn,
    current_user: User = Depends(get_current_active_user),
    mongo_client: AsyncIOMotorClient = Depends(get_mongo_client)
):
    db = mongo_client.paisaflow
    now = datetime.utcnow()
    docs = []
    for m in payload.messages:
        docs.append({
            "user_id": str(current_user.id),
            "sms_text": m.sms_text,
            "sender": m.sender,
            "received_at": m.received_at,
            "ingested_at": now,
            "parsed": False,
            "parse_attempts": 0,
            "parse_result": None,
            "feedback": None,
        })
    res = await db.raw_sms.insert_many(docs)
    return {"inserted": len(res.inserted_ids)}

@router.get("/raw/{user_id}")
async def get_raw_sms(user_id: str, mongo_client=Depends(get_mongo_client), parsed: bool = None):
    db = mongo_client.paisaflow
    q = {"user_id": user_id}
    if parsed is not None:
        q["parsed"] = bool(parsed)
    cursor = db.raw_sms.find(q).sort("ingested_at", -1).limit(200)
    docs = []
    async for doc in cursor:
        doc["_id"] = str(doc["_id"])
        docs.append(doc)
    return {"count": len(docs), "messages": docs}

@router.post("/feedback/{raw_sms_id}")
async def feedback(raw_sms_id: str, fb: FeedbackIn, current_user: User = Depends(get_current_active_user), mongo_client=Depends(get_mongo_client)):
    db = mongo_client.paisaflow
    update = {"$set": {"feedback": {"user_id": str(current_user.id), "corrections": fb.dict(), "ts": datetime.utcnow()}}}
    await db.raw_sms.update_one({"_id": ObjectId(raw_sms_id)}, update)
    return {"message": "Feedback stored"}
