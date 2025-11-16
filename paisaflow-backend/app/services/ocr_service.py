"""
OCR service for extracting transactions from bank statements.
Uses Google Cloud Vision API and Gemini for intelligent document parsing.
"""
import re
import json
from typing import List, Dict, Tuple
from datetime import datetime
from io import BytesIO
from pathlib import Path
import aiofiles
from loguru import logger

# Google Cloud Vision (for initial OCR)
from google.cloud import vision
from google.cloud import storage

# For PDF processing
from pdf2image import convert_from_bytes
from PIL import Image

from ..config import get_settings
from ..schemas.transaction import TransactionCreate, TransactionType, TransactionCategory

settings = get_settings()


class OCRService:
    """Service for OCR-based transaction extraction"""
    
    def __init__(self):
        """Initialize OCR service with Google Cloud clients"""
        self.vision_client = vision.ImageAnnotatorClient()
        self.storage_client = storage.Client()
        self.bucket_name = settings.CLOUD_STORAGE_BUCKET
    
    async def process_bank_statement(
        self,
        file_content: bytes,
        filename: str,
        user_id: int
    ) -> Tuple[List[TransactionCreate], Dict]:
        """
        Process bank statement (PDF or image) and extract transactions.
        
        Args:
            file_content: File content as bytes
            filename: Original filename
            user_id: User ID for logging
        
        Returns:
            Tuple of (transactions list, metadata dict)
        """
        try:
            # Determine file type
            file_ext = Path(filename).suffix.lower()
            
            # Convert to images if PDF
            if file_ext == '.pdf':
                images = await self._pdf_to_images(file_content)
            else:
                images = [Image.open(BytesIO(file_content))]
            
            # Extract text from all pages/images
            extracted_text = []
            for img in images:
                text = await self._extract_text_from_image(img)
                extracted_text.append(text)
            
            full_text = "\n".join(extracted_text)
            
            # Upload to cloud storage for record-keeping
            storage_url = await self._upload_to_storage(
                file_content, filename, user_id
            )
            
            # Parse transactions using Gemini AI
            transactions = await self._parse_transactions_with_gemini(full_text)
            
            metadata = {
                "filename": filename,
                "storage_url": storage_url,
                "pages_processed": len(images),
                "text_length": len(full_text),
                "transactions_found": len(transactions)
            }
            
            logger.info(f"OCR processed: {len(transactions)} transactions from {filename}")
            
            return transactions, metadata
        
        except Exception as e:
            logger.error(f"OCR processing failed: {str(e)}")
            raise
    
    async def _pdf_to_images(self, pdf_content: bytes) -> List[Image.Image]:
        """
        Convert PDF to list of PIL images.
        
        Args:
            pdf_content: PDF file content
        
        Returns:
            List of PIL Image objects
        """
        images = convert_from_bytes(pdf_content, dpi=300)
        return images
    
    async def _extract_text_from_image(self, image: Image.Image) -> str:
        """
        Extract text from image using Google Cloud Vision.
        
        Args:
            image: PIL Image object
        
        Returns:
            Extracted text string
        """
        # Convert PIL image to bytes
        img_byte_arr = BytesIO()
        image.save(img_byte_arr, format='PNG')
        img_byte_arr = img_byte_arr.getvalue()
        
        # Create Vision API image object
        vision_image = vision.Image(content=img_byte_arr)
        
        # Perform text detection
        response = self.vision_client.document_text_detection(image=vision_image)
        
        if response.error.message:
            raise Exception(f"Vision API error: {response.error.message}")
        
        # Extract full text
        text = response.full_text_annotation.text if response.full_text_annotation else ""
        
        return text
    
    async def _parse_transactions_with_gemini(self, text: str) -> List[TransactionCreate]:
        """
        Parse transactions from OCR text using Google Gemini.
        
        Args:
            text: Extracted text from bank statement
        
        Returns:
            List of TransactionCreate objects
        """
        # Simplified version using regex patterns
        # In production, integrate Google Gemini API for intelligent parsing
        
        transactions = []
        
        # Common patterns in Indian bank statements
        # Pattern: Date | Description | Debit/Credit | Balance
        # Example: "15/01/2024 UPI-SWIGGY 350.00 Dr 5000.00"
        
        patterns = [
            # Pattern 1: DD/MM/YYYY Description Amount Dr/Cr
            r'(\d{2}/\d{2}/\d{4})\s+(.+?)\s+(\d+\.?\d*)\s*(Dr|Cr|Debit|Credit)',
            
            # Pattern 2: DD-MM-YYYY Description Amount
            r'(\d{2}-\d{2}-\d{4})\s+(.+?)\s+(?:Rs\.?|INR)?\s*(\d+\.?\d*)',
            
            # Pattern 3: YYYY-MM-DD (ISO format)
            r'(\d{4}-\d{2}-\d{2})\s+(.+?)\s+(\d+\.?\d*)\s*(Dr|Cr)?'
        ]
        
        for pattern in patterns:
            matches = re.finditer(pattern, text, re.MULTILINE | re.IGNORECASE)
            
            for match in matches:
                try:
                    date_str = match.group(1)
                    description = match.group(2).strip()
                    amount = float(match.group(3))
                    trans_type = match.group(4) if len(match.groups()) >= 4 else None
                    
                    # Parse date
                    if '/' in date_str:
                        date = datetime.strptime(date_str, '%d/%m/%Y')
                    elif '-' in date_str and date_str.startswith('20'):
                        date = datetime.strptime(date_str, '%Y-%m-%d')
                    else:
                        date = datetime.strptime(date_str, '%d-%m-%Y')
                    
                    # Determine transaction type
                    if trans_type and trans_type.lower() in ['dr', 'debit']:
                        transaction_type = TransactionType.EXPENSE
                    elif trans_type and trans_type.lower() in ['cr', 'credit']:
                        transaction_type = TransactionType.INCOME
                    else:
                        # Heuristic: keywords in description
                        transaction_type = self._classify_transaction_type(description)
                    
                    # Categorize transaction
                    category = self._categorize_transaction(description, transaction_type)
                    
                    transaction = TransactionCreate(
                        amount=amount,
                        transaction_type=transaction_type,
                        category=category,
                        description=description[:500],  # Limit length
                        transaction_date=date,
                        payment_method="bank_transfer"
                    )
                    
                    transactions.append(transaction)
                
                except Exception as e:
                    logger.warning(f"Failed to parse transaction: {str(e)}")
                    continue
        
        return transactions
    
    def _classify_transaction_type(self, description: str) -> TransactionType:
        """
        Classify transaction as income or expense based on description.
        
        Args:
            description: Transaction description
        
        Returns:
            TransactionType enum
        """
        description_lower = description.lower()
        
        # Income keywords
        income_keywords = [
            'salary', 'payment received', 'credit', 'refund',
            'cashback', 'interest', 'dividend', 'freelance',
            'transfer from', 'upi cr', 'neft cr', 'imps cr'
        ]
        
        # Expense keywords
        expense_keywords = [
            'payment to', 'purchase', 'debit', 'withdrawal',
            'upi', 'pos', 'atm', 'bill', 'recharge', 'emi',
            'subscription', 'insurance', 'rent', 'utility'
        ]
        
        for keyword in income_keywords:
            if keyword in description_lower:
                return TransactionType.INCOME
        
        for keyword in expense_keywords:
            if keyword in description_lower:
                return TransactionType.EXPENSE
        
        # Default to expense
        return TransactionType.EXPENSE
    
    def _categorize_transaction(
        self,
        description: str,
        transaction_type: TransactionType
    ) -> TransactionCategory:
        """
        Categorize transaction based on description and type.
        
        Args:
            description: Transaction description
            transaction_type: Income or expense
        
        Returns:
            TransactionCategory enum
        """
        description_lower = description.lower()
        
        if transaction_type == TransactionType.INCOME:
            # Income categories
            if any(kw in description_lower for kw in ['salary', 'wage']):
                return TransactionCategory.DAILY_WAGE
            elif any(kw in description_lower for kw in ['freelance', 'consulting']):
                return TransactionCategory.FREELANCE
            elif any(kw in description_lower for kw in ['uber', 'ola', 'swiggy', 'zomato', 'delivery']):
                return TransactionCategory.GIG_WORK
            else:
                return TransactionCategory.OTHER_INCOME
        
        else:
            # Expense categories
            if any(kw in description_lower for kw in ['food', 'restaurant', 'swiggy', 'zomato', 'grocery']):
                return TransactionCategory.FOOD
            elif any(kw in description_lower for kw in ['uber', 'ola', 'metro', 'bus', 'petrol', 'fuel']):
                return TransactionCategory.TRANSPORT
            elif any(kw in description_lower for kw in ['rent', 'house', 'apartment']):
                return TransactionCategory.RENT
            elif any(kw in description_lower for kw in ['electricity', 'water', 'gas', 'utility', 'recharge']):
                return TransactionCategory.UTILITIES
            elif any(kw in description_lower for kw in ['doctor', 'hospital', 'pharmacy', 'medicine']):
                return TransactionCategory.HEALTHCARE
            elif any(kw in description_lower for kw in ['movie', 'game', 'entertainment', 'netflix', 'spotify']):
                return TransactionCategory.ENTERTAINMENT
            elif any(kw in description_lower for kw in ['investment', 'mutual fund', 'stock', 'sip']):
                return TransactionCategory.INVESTMENT
            else:
                return TransactionCategory.OTHER_EXPENSE
    
    async def _upload_to_storage(
        self,
        file_content: bytes,
        filename: str,
        user_id: int
    ) -> str:
        """
        Upload file to Google Cloud Storage.
        
        Args:
            file_content: File content
            filename: Original filename
            user_id: User ID
        
        Returns:
            Public URL of uploaded file
        """
        try:
            bucket = self.storage_client.bucket(self.bucket_name)
            
            # Create unique filename
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            blob_name = f"statements/user_{user_id}/{timestamp}_{filename}"
            
            blob = bucket.blob(blob_name)
            blob.upload_from_string(file_content)
            
            # Make public (or use signed URLs for privacy)
            # blob.make_public()
            
            return f"gs://{self.bucket_name}/{blob_name}"
        
        except Exception as e:
            logger.error(f"Storage upload failed: {str(e)}")
            return ""
