from pymongo import MongoClient
from app.tasks.sms_tasks import process_raw_sms
import os

MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017")
client = MongoClient(MONGO_URI)
db = client.paisaflow

unparsed = db.raw_sms.find({"parsed": False})
count = 0
for doc in unparsed:
    print(f"Triggering task for {doc['_id']}")
    process_raw_sms.delay(str(doc["_id"]))
    count += 1

print(f"Triggered {count} tasks")
