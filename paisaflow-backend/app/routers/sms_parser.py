"""
SMS parsing API endpoints.
Handles SMS-based transaction extraction.
"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime
import os
from motor.motor_asyncio import AsyncIOMotorClient
from bson import ObjectId

from ..database import get_db
from ..schemas.transaction import TransactionResponse, TransactionCreate
from ..services.sms_service import SMSParserService
from ..services.transaction_service import TransactionService
from ..utils.security import get_current_active_user
from ..models.user import User
from ..tasks.sms_tasks import process_raw_sms
from loguru import logger

router = APIRouter(prefix="/sms", tags=["SMS Parser"])


class SMSInput(BaseModel):
    """Schema for SMS input"""
    sms_text: str


class BulkSMSInput(BaseModel):
    """Schema for bulk SMS input"""
    sms_messages: List[str]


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


def get_mongo_client():
    mongo_uri = os.getenv("MONGO_URI", "mongodb://localhost:27017")
    return AsyncIOMotorClient(mongo_uri)


@router.post("/parse", response_model=dict)
async def parse_single_sms(
    sms_input: SMSInput,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Parse a single SMS message and extract transaction.
    
    Automatically detects transaction type (income/expense),
    amount, date, and categorizes the transaction.
    
    Returns the parsed transaction and saves it to database.
    """
    sms_service = SMSParserService()
    
    # Validate SMS
    if not sms_service.validate_sms(sms_input.sms_text):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="SMS does not appear to be a valid transaction message"
        )
    
    # Parse SMS
    transaction_dict = sms_service.parse_sms(sms_input.sms_text)
    
    if not transaction_dict:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Could not parse transaction from SMS"
        )
        
    # Convert to schema
    try:
        transaction = TransactionCreate(
            amount=transaction_dict["amount"],
            transaction_type=transaction_dict["transaction_type"],
            category=transaction_dict["category"],
            description=transaction_dict.get("description"),
            transaction_date=datetime.fromisoformat(transaction_dict["date"]) if transaction_dict.get("date") else datetime.now(),
            payment_method=transaction_dict.get("payment_method"),
            is_recurring=False
        )
    except Exception as e:
        logger.error(f"Schema validation failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Parsed data invalid for transaction creation"
        )
    
    # Save to database
    try:
        saved_transaction = await TransactionService.create_transaction(
            transaction, current_user.id, db
        )
        
        return {
            "message": "SMS parsed successfully",
            "transaction": TransactionResponse.model_validate(saved_transaction)
        }
    
    except Exception as e:
        logger.error(f"Failed to save SMS transaction: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to save transaction"
        )


@router.post("/parse-bulk", response_model=dict)
async def parse_bulk_sms(
    bulk_input: BulkSMSInput,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Parse multiple SMS messages in bulk.
    
    Useful for processing SMS backup or forwarding multiple
    transaction messages at once.
    
    Returns list of successfully parsed transactions.
    """
    sms_service = SMSParserService()
    
    # Parse all SMS
    transaction_dicts = sms_service.parse_bulk_sms(bulk_input.sms_messages)
    
    transactions = []
    for td in transaction_dicts:
        try:
            t = TransactionCreate(
                amount=td["amount"],
                transaction_type=td["transaction_type"],
                category=td["category"],
                description=td.get("description"),
                transaction_date=datetime.fromisoformat(td["date"]) if td.get("date") else datetime.now(),
                payment_method=td.get("payment_method"),
                is_recurring=False
            )
            transactions.append(t)
        except Exception:
            continue
    
    if not transactions:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Could not parse any transactions from provided SMS messages"
        )
    
    # Save to database
    saved_transactions = []
    errors = []
    
    for trans in transactions:
        try:
            saved = await TransactionService.create_transaction(
                trans, current_user.id, db
            )
            saved_transactions.append(saved)
        except Exception as e:
            errors.append(str(e))
            logger.warning(f"Failed to save transaction: {str(e)}")
    
    return {
        "message": "Bulk SMS parsing completed",
        "total_sms": len(bulk_input.sms_messages),
        "transactions_parsed": len(transactions),
        "transactions_saved": len(saved_transactions),
        "errors": len(errors),
        "transactions": [
            TransactionResponse.model_validate(t) for t in saved_transactions
        ]
    }


@router.post("/validate", response_model=dict)
async def validate_sms(sms_input: SMSInput):
    """
    Validate if an SMS message is a transaction message.
    
    Does not save to database, only checks if SMS can be parsed.
    """
    sms_service = SMSParserService()
    
    is_valid = sms_service.validate_sms(sms_input.sms_text)
    
    if is_valid:
        transaction = sms_service.parse_sms(sms_input.sms_text)
        
        return {
            "valid": True,
            "message": "Valid transaction SMS",
            "preview": {
                "amount": transaction["amount"] if transaction else None,
                "type": transaction["transaction_type"] if transaction else None,
                "category": transaction["category"] if transaction else None
            }
        }
    
    return {
        "valid": False,
        "message": "Not a valid transaction SMS"
    }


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
    
    # Trigger processing task
    process_raw_sms.delay(str(result.inserted_id))
    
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
    
    # Trigger processing for each inserted SMS
    for sms_id in res.inserted_ids:
        process_raw_sms.delay(str(sms_id))
        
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
