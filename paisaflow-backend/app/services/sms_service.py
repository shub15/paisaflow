"""
SMS parsing service for extracting transactions from SMS messages.
Handles common Indian bank and UPI SMS formats using regex and NLP.
"""
import re
import dateparser
from datetime import datetime
from typing import Optional, Dict, List
from loguru import logger
import spacy

from ..schemas.transaction import TransactionCreate, TransactionType, TransactionCategory

# Load spaCy model
try:
    nlp = spacy.load("en_core_web_sm")
except OSError:
    logger.warning("Downloading en_core_web_sm model...")
    from spacy.cli import download
    download("en_core_web_sm")
    nlp = spacy.load("en_core_web_sm")


class SMSParserService:
    """Service for parsing transaction SMS messages"""
    
    AMOUNT_RE = re.compile(r'(?:INR|Rs\.?|Rs)\s*([0-9\.,]+)', re.IGNORECASE)
    COMMA_REMOVER = re.compile(r'[,\s]')
    
    def parse_sms(self, sms_text: str, sender: Optional[str] = None) -> Optional[Dict]:
        """
        Parse transaction from SMS text.
        
        Args:
            sms_text: SMS message text
            sender: Sender ID (optional)
        
        Returns:
            Dictionary with parsed transaction data or None
        """
        try:
            sms = sms_text.strip()
            result = {
                "raw": sms,
                "amount": None,
                "date": None,
                "merchant": None,
                "transaction_type": None,
                "category": None,
                "payment_method": "other",
                "description": None,
                "confidence": 0.0,
                "parsing_steps": []
            }
            
            # 1. Amount extraction
            m = self.AMOUNT_RE.search(sms)
            if m:
                amt_str = m.group(1)
                amt_norm = self.COMMA_REMOVER.sub('', amt_str)
                try:
                    result["amount"] = float(amt_norm)
                    result["parsing_steps"].append("amount_regex")
                except ValueError:
                    logger.debug("Amount parse failed")

            # 2. Date extraction
            try:
                dt = dateparser.parse(sms, languages=['en'])
                if dt:
                    result["date"] = dt.isoformat()
                    result["parsing_steps"].append("dateparser")
            except Exception:
                pass
            
            if not result["date"]:
                result["date"] = datetime.now().isoformat()

            # 3. Transaction Type & Method
            low = sms.lower()
            if any(w in low for w in ["credited", "received", "deposit", "inward"]):
                result["transaction_type"] = TransactionType.INCOME
                result["parsing_steps"].append("direction_keywords_income")
            elif any(w in low for w in ["debited", "withdrawn", "paid", "spent", "transfer to", "sent"]):
                result["transaction_type"] = TransactionType.EXPENSE
                result["parsing_steps"].append("direction_keywords_expense")
            
            # Method detection
            if "upi" in low:
                result["payment_method"] = "upi"
            elif any(w in low for w in ["atm", "cash"]):
                result["payment_method"] = "cash"
            elif any(w in low for w in ["debit card", "credit card", "card"]):
                result["payment_method"] = "card"
            elif any(w in low for w in ["neft", "imps", "rtgs"]):
                result["payment_method"] = "bank_transfer"

            # 4. Merchant/Description Extraction (NER)
            if not result["merchant"] or result["transaction_type"] is None:
                doc = nlp(sms)
                for ent in doc.ents:
                    if ent.label_ == "MONEY" and result["amount"] is None:
                        try:
                            result["amount"] = float(self.COMMA_REMOVER.sub('', ent.text))
                            result["parsing_steps"].append("ner_money")
                        except:
                            pass
                    if ent.label_ in ("ORG", "PERSON", "GPE") and not result["merchant"]:
                        result["merchant"] = ent.text
                        result["parsing_steps"].append("ner_merchant")
            
            result["description"] = result["merchant"] or sms[:50]

            # 5. Categorization
            if result["transaction_type"] == TransactionType.EXPENSE:
                if any(w in low for w in ["fuel", "petrol", "diesel"]):
                    result["category"] = TransactionCategory.TRANSPORT
                elif any(w in low for w in ["swiggy", "zomato", "restaurant", "food", "burger", "pizza"]):
                    result["category"] = TransactionCategory.FOOD
                elif any(w in low for w in ["uber", "ola", "metro", "train", "bus"]):
                    result["category"] = TransactionCategory.TRANSPORT
                elif any(w in low for w in ["recharge", "bill", "electricity", "wifi"]):
                    result["category"] = TransactionCategory.UTILITIES
                elif any(w in low for w in ["netflix", "prime", "spotify", "movie"]):
                    result["category"] = TransactionCategory.ENTERTAINMENT
                elif any(w in low for w in ["medicine", "pharmacy", "doctor", "hospital"]):
                    result["category"] = TransactionCategory.HEALTHCARE
                else:
                    result["category"] = TransactionCategory.OTHER_EXPENSE
            
            elif result["transaction_type"] == TransactionType.INCOME:
                if any(w in low for w in ["salary", "wage", "payroll"]):
                    result["category"] = TransactionCategory.DAILY_WAGE # Mapping to available enum
                elif any(w in low for w in ["refund", "cashback"]):
                    result["category"] = TransactionCategory.OTHER_INCOME
                else:
                    result["category"] = TransactionCategory.OTHER_INCOME

            # 6. Confidence Scoring
            score = 0.0
            if result["amount"] is not None: score += 0.5
            if result["transaction_type"] is not None: score += 0.3
            if result["merchant"]: score += 0.1
            if result["date"]: score += 0.1
            result["confidence"] = round(min(score, 1.0), 2)
            
            # Return only if we have at least amount and type, or high confidence
            if result["amount"] and result["transaction_type"]:
                logger.info(f"SMS parsed: {result['transaction_type']} of {result['amount']}")
                return result
            
            logger.warning("SMS parsing incomplete or low confidence")
            return None

        except Exception as e:
            logger.error(f"SMS parsing failed: {str(e)}")
            return None

    def validate_sms(self, sms_text: str) -> bool:
        """
        Check if SMS is a valid transaction message.
        """
        # Must contain amount
        if not self.AMOUNT_RE.search(sms_text):
            return False
        
        # Must contain transaction keywords
        keywords = ['debited', 'credited', 'paid', 'received', 'withdrawn', 'transferred', 'sent', 'spent']
        if not any(kw in sms_text.lower() for kw in keywords):
            return False
        
        return True

    def parse_bulk_sms(self, sms_list: List[str]) -> List[Dict]:
        """
        Parse multiple SMS messages.
        """
        transactions = []
        for sms_text in sms_list:
            transaction = self.parse_sms(sms_text)
            if transaction:
                transactions.append(transaction)
        
        logger.info(f"Parsed {len(transactions)} from {len(sms_list)} SMS messages")
        return transactions
