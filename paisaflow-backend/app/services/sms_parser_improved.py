# app/services/sms_parser_improved.py
import re
import dateparser
from typing import Optional, Dict
from loguru import logger
import spacy

nlp = spacy.load("en_core_web_sm")  # load in worker environment

AMOUNT_RE = re.compile(r'(?:INR|Rs\.?|Rs)\s*([0-9\.,]+)', re.IGNORECASE)
COMMA_REMOVER = re.compile(r'[,\s]')

class ImprovedSMSParser:
    def __init__(self):
        # Bank templates could be loaded from a config file
        self.templates = [...]  

    def parse_sms(self, sms_text: str, sender: Optional[str] = None) -> dict:
        sms = sms_text.strip()
        result = {"raw": sms, "amount": None, "date": None, "merchant": None,
                  "transaction_type": None, "category": None, "confidence": 0.0,
                  "parsing_steps": []}
        # 1) amount extraction (robust)
        m = AMOUNT_RE.search(sms)
        if m:
            amt_str = m.group(1)
            # remove commas and normalize
            amt_norm = COMMA_REMOVER.sub('', amt_str)
            try:
                result["amount"] = float(amt_norm)
                result["parsing_steps"].append("amount_regex")
            except ValueError:
                logger.debug("amount parse fail")

        # 2) date extraction using dateparser
        dt = None
        try:
            dt = dateparser.parse(sms, languages=['en'])
            if dt:
                result["date"] = dt.isoformat()
                result["parsing_steps"].append("dateparser")
        except Exception:
            pass

        # 3) quick keyword-based direction
        low = sms.lower()
        if any(w in low for w in ["credited", "received", "deposit", "inward"]):
            result["transaction_type"] = "INCOME"
            result["parsing_steps"].append("direction_keywords_income")
        elif any(w in low for w in ["debited", "withdrawn", "paid", "spent", "transfer to", "sent"]):
            result["transaction_type"] = "EXPENSE"
            result["parsing_steps"].append("direction_keywords_expense")

        # 4) try spaCy NER if merchant missing or ambiguous
        if not result["merchant"] or result["transaction_type"] is None:
            doc = nlp(sms)
            for ent in doc.ents:
                if ent.label_ == "MONEY" and result["amount"] is None:
                    # fallback amount
                    try:
                        result["amount"] = float(COMMA_REMOVER.sub('', ent.text))
                        result["parsing_steps"].append("ner_money")
                    except:
                        pass
                if ent.label_ in ("ORG", "PERSON", "GPE") and not result["merchant"]:
                    result["merchant"] = ent.text
                    result["parsing_steps"].append("ner_merchant")

        # 5) categories via heuristics (you can replace with ML later)
        if result["transaction_type"] == "EXPENSE":
            if any(w in low for w in ["fuel", "petrol", "diesel"]):
                result["category"] = "TRANSPORT"
            elif any(w in low for w in ["swiggy", "zomato", "restaurant", "food"]):
                result["category"] = "FOOD"
            else:
                result["category"] = "OTHER_EXPENSE"

        if result["transaction_type"] == "INCOME" and not result["category"]:
            if any(w in low for w in ["salary", "wage", "payroll"]):
                result["category"] = "SALARY"
            else:
                result["category"] = "OTHER_INCOME"

        # 6) confidence scoring (simple)
        score = 0.0
        if result["amount"] is not None: score += 0.5
        if result["transaction_type"] is not None: score += 0.3
        if result["merchant"]: score += 0.1
        if result["date"]: score += 0.1
        result["confidence"] = round(min(score, 1.0), 2)
        return result
