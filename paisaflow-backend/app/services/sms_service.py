"""
SMS parsing service for extracting transactions from SMS messages.
Handles common Indian bank and UPI SMS formats.
"""
import re
from datetime import datetime
from typing import Optional, Dict
from loguru import logger

from ..schemas.transaction import TransactionCreate, TransactionType, TransactionCategory


class SMSParserService:
    """Service for parsing transaction SMS messages"""
    
    # Common SMS patterns from Indian banks and UPI
    SMS_PATTERNS = [
        # UPI transactions
        {
            'pattern': r'Rs\.?(\d+\.?\d*)\s+(?:debited|paid|sent).*?to\s+(.+?)\s+(?:via|on|using)\s+UPI.*?(\d{2}[/-]\d{2}[/-]\d{4}|\d{2}\s+\w+\s+\d{4})',
            'type': TransactionType.EXPENSE,
            'method': 'upi'
        },
        {
            'pattern': r'Rs\.?(\d+\.?\d*)\s+(?:credited|received).*?from\s+(.+?)\s+(?:via|on|using)\s+UPI.*?(\d{2}[/-]\d{2}[/-]\d{4}|\d{2}\s+\w+\s+\d{4})',
            'type': TransactionType.INCOME,
            'method': 'upi'
        },
        
        # Card transactions
        {
            'pattern': r'Rs\.?(\d+\.?\d*)\s+(?:debited|spent).*?(?:at|on)\s+(.+?)\s+(?:on|dated)\s+(\d{2}[/-]\d{2}[/-]\d{4})',
            'type': TransactionType.EXPENSE,
            'method': 'card'
        },
        
        # NEFT/IMPS/RTGS
        {
            'pattern': r'Rs\.?(\d+\.?\d*)\s+(?:credited|deposited).*?(?:NEFT|IMPS|RTGS).*?(?:from|by)\s+(.+?)(?:\s+on|\s+dated|\s+A\/c).*?(\d{2}[/-]\d{2}[/-]\d{4})',
            'type': TransactionType.INCOME,
            'method': 'bank_transfer'
        },
        
        # ATM withdrawals
        {
            'pattern': r'Rs\.?(\d+\.?\d*)\s+(?:withdrawn|debited).*?ATM.*?(\d{2}[/-]\d{2}[/-]\d{4})',
            'type': TransactionType.EXPENSE,
            'method': 'atm'
        },
        
        # Generic debit/credit
        {
            'pattern': r'(?:INR|Rs\.?)\s*(\d+\.?\d*)\s+(?:debited|withdrawn).*?(?:on|dated)\s+(\d{2}[/-]\d{2}[/-]\d{4})',
            'type': TransactionType.EXPENSE,
            'method': 'bank_transfer'
        },
        {
            'pattern': r'(?:INR|Rs\.?)\s*(\d+\.?\d*)\s+(?:credited|deposited).*?(?:on|dated)\s+(\d{2}[/-]\d{2}[/-]\d{4})',
            'type': TransactionType.INCOME,
            'method': 'bank_transfer'
        }
    ]
    
    def parse_sms(self, sms_text: str) -> Optional[TransactionCreate]:
        """
        Parse transaction from SMS text.
        
        Args:
            sms_text: SMS message text
        
        Returns:
            TransactionCreate object if parsing successful, None otherwise
        """
        try:
            # Clean SMS text
            sms_text = sms_text.strip()
            
            # Try each pattern
            for pattern_config in self.SMS_PATTERNS:
                match = re.search(
                    pattern_config['pattern'],
                    sms_text,
                    re.IGNORECASE
                )
                
                if match:
                    # Extract components
                    amount = float(match.group(1))
                    
                    # Extract description (merchant/sender)
                    description = None
                    if len(match.groups()) >= 2:
                        description = match.group(2).strip()
                    
                    # Extract date
                    date_str = None
                    if len(match.groups()) >= 3:
                        date_str = match.group(3)
                    
                    # Parse date
                    transaction_date = self._parse_date(date_str) if date_str else datetime.now()
                    
                    # Build description from SMS if not extracted
                    if not description:
                        description = self._extract_description(sms_text, pattern_config['type'])
                    
                    # Categorize transaction
                    category = self._categorize_from_description(
                        description,
                        pattern_config['type']
                    )
                    
                    transaction = TransactionCreate(
                        amount=amount,
                        transaction_type=pattern_config['type'],
                        category=category,
                        description=description[:500],
                        transaction_date=transaction_date,
                        payment_method=pattern_config['method'],
                        is_recurring=False
                    )
                    
                    logger.info(f"SMS parsed: {transaction.transaction_type} of Rs.{amount}")
                    return transaction
            
            # No pattern matched
            logger.warning("No pattern matched for SMS")
            return None
        
        except Exception as e:
            logger.error(f"SMS parsing failed: {str(e)}")
            return None
    
    def parse_bulk_sms(self, sms_list: list[str]) -> list[TransactionCreate]:
        """
        Parse multiple SMS messages.
        
        Args:
            sms_list: List of SMS texts
        
        Returns:
            List of parsed transactions
        """
        transactions = []
        
        for sms_text in sms_list:
            transaction = self.parse_sms(sms_text)
            if transaction:
                transactions.append(transaction)
        
        logger.info(f"Parsed {len(transactions)} from {len(sms_list)} SMS messages")
        return transactions
    
    def _parse_date(self, date_str: str) -> datetime:
        """
        Parse date from various formats.
        
        Args:
            date_str: Date string from SMS
        
        Returns:
            datetime object
        """
        # Try different formats
        formats = [
            '%d/%m/%Y',
            '%d-%m-%Y',
            '%d/%m/%y',
            '%d-%m-%y',
            '%d %b %Y',
            '%d %B %Y'
        ]
        
        for fmt in formats:
            try:
                return datetime.strptime(date_str, fmt)
            except ValueError:
                continue
        
        # Default to current date if parsing fails
        return datetime.now()
    
    def _extract_description(self, sms_text: str, transaction_type: TransactionType) -> str:
        """
        Extract meaningful description from SMS text.
        
        Args:
            sms_text: Full SMS text
            transaction_type: Transaction type
        
        Returns:
            Description string
        """
        # Remove common bank prefixes
        sms_text = re.sub(r'^[A-Z]{2,4}-[A-Z]{2,6}:\s*', '', sms_text)
        
        # Extract first meaningful part
        parts = sms_text.split('.')
        if parts:
            return parts[0].strip()[:200]
        
        return sms_text[:200]
    
    def _categorize_from_description(
        self,
        description: str,
        transaction_type: TransactionType
    ) -> TransactionCategory:
        """
        Categorize transaction based on description.
        
        Args:
            description: Transaction description
            transaction_type: Income or expense
        
        Returns:
            TransactionCategory enum
        """
        description_lower = description.lower()
        
        if transaction_type == TransactionType.INCOME:
            if any(kw in description_lower for kw in ['salary', 'wage']):
                return TransactionCategory.DAILY_WAGE
            elif any(kw in description_lower for kw in ['freelance', 'payment']):
                return TransactionCategory.FREELANCE
            elif any(kw in description_lower for kw in ['uber', 'ola', 'swiggy', 'zomato']):
                return TransactionCategory.GIG_WORK
            else:
                return TransactionCategory.OTHER_INCOME
        
        else:
            if any(kw in description_lower for kw in ['swiggy', 'zomato', 'food', 'restaurant', 'grocery']):
                return TransactionCategory.FOOD
            elif any(kw in description_lower for kw in ['uber', 'ola', 'metro', 'petrol']):
                return TransactionCategory.TRANSPORT
            elif any(kw in description_lower for kw in ['rent', 'house']):
                return TransactionCategory.RENT
            elif any(kw in description_lower for kw in ['electricity', 'water', 'gas', 'recharge', 'mobile']):
                return TransactionCategory.UTILITIES
            elif any(kw in description_lower for kw in ['pharmacy', 'medicine', 'hospital']):
                return TransactionCategory.HEALTHCARE
            elif any(kw in description_lower for kw in ['netflix', 'spotify', 'prime', 'hotstar']):
                return TransactionCategory.ENTERTAINMENT
            elif any(kw in description_lower for kw in ['mutual', 'sip', 'investment']):
                return TransactionCategory.INVESTMENT
            else:
                return TransactionCategory.OTHER_EXPENSE
    
    def validate_sms(self, sms_text: str) -> bool:
        """
        Check if SMS is a valid transaction message.
        
        Args:
            sms_text: SMS text
        
        Returns:
            True if valid transaction SMS
        """
        # Must contain amount
        if not re.search(r'(?:Rs\.?|INR)\s*\d+', sms_text, re.IGNORECASE):
            return False
        
        # Must contain transaction keywords
        keywords = ['debited', 'credited', 'paid', 'received', 'withdrawn', 'transferred', 'sent']
        if not any(kw in sms_text.lower() for kw in keywords):
            return False
        
        return True
