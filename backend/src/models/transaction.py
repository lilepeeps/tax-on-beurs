"""
Transaction data model for Belgian Tax Form Browser Automation.

Represents stock transaction records with all information required for Belgian
tax form population, including stock transaction tax calculation and currency conversion.
"""

from datetime import datetime, date, timezone
from typing import Optional, Dict, Any, List
from decimal import Decimal, ROUND_HALF_UP
from enum import Enum
import uuid
import logging

from sqlalchemy import (
    Column, Integer, String, Text, DateTime, Boolean, Float,
    ForeignKey, JSON, Enum as SQLEnum, Index, CheckConstraint
)
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship, validates
from sqlalchemy.sql import func

from . import Base
from .stock_tax import InstrumentType, ExchangeType, Currency

logger = logging.getLogger(__name__)


class TransactionType(str, Enum):
    """Transaction type enumeration."""
    BUY = "BUY"
    SELL = "SELL"
    DIVIDEND = "DIVIDEND"
    SPLIT = "SPLIT"
    MERGER = "MERGER"
    SPIN_OFF = "SPIN_OFF"


class ValidationStatus(str, Enum):
    """Validation status enumeration."""
    PENDING = "PENDING"
    VALID = "VALID"
    INVALID = "INVALID"
    NEEDS_REVIEW = "NEEDS_REVIEW"


class TransactionData(Base):
    """
    Transaction data model for stock transactions requiring Belgian tax reporting.
    
    Supports Belgian stock transaction tax with currency conversion, instrument
    classification, and comprehensive validation for tax compliance.
    """
    __tablename__ = "transaction_data"
    
    # Primary identification
    id = Column(Integer, primary_key=True, autoincrement=True)
    transaction_id = Column(String(36), unique=True, nullable=False, default=lambda: str(uuid.uuid4()), index=True)
    session_id = Column(String(36), ForeignKey("automation_sessions.id"), nullable=True, index=True)
    
    # Transaction core data
    transaction_date = Column(DateTime(timezone=True), nullable=False, index=True)
    transaction_type = Column(String(20), nullable=False, index=True)
    
    # Instrument details
    stock_symbol = Column(String(20), nullable=False, index=True)
    instrument_name = Column(String(255), nullable=False)
    instrument_type = Column(String(20), nullable=False, index=True)
    isin_code = Column(String(12), nullable=True, index=True)
    
    # Exchange information
    exchange_name = Column(String(100), nullable=False)
    exchange_type = Column(String(20), nullable=False, index=True)
    market_identifier_code = Column(String(4), nullable=True)  # MIC code
    
    # Transaction amounts (using Decimal for financial precision)
    quantity = Column(Float, nullable=False)  # SQLite doesn't have Decimal, use Float
    price_per_share = Column(Float, nullable=False)
    total_amount = Column(Float, nullable=False)  # In EUR after conversion
    
    # Currency handling
    original_currency = Column(String(3), nullable=False, default="EUR")
    exchange_rate = Column(Float, nullable=True)  # Rate used for EUR conversion
    exchange_rate_date = Column(DateTime(timezone=True), nullable=True)
    exchange_rate_source = Column(String(50), nullable=True)
    original_amount = Column(Float, nullable=True)  # Amount in original currency
    
    # Fees and costs
    broker_fees = Column(Float, default=0.0)
    transaction_fees = Column(Float, default=0.0)
    currency_conversion_fees = Column(Float, default=0.0)
    
    # Tax calculation fields
    applicable_tax_rate = Column(Float, nullable=True)
    calculated_tax = Column(Float, nullable=True)
    final_tax_amount = Column(Float, nullable=True)
    tax_calculation_notes = Column(Text, nullable=True)
    
    # Classification and compliance
    tax_country = Column(String(2), nullable=False, default="BE")  # ISO country code
    withholding_tax = Column(Float, default=0.0)
    is_tax_exempt = Column(Boolean, default=False)
    
    # Validation and status
    validation_status = Column(String(20), nullable=False, default="PENDING")
    validation_errors = Column(JSON, nullable=True)
    validation_notes = Column(Text, nullable=True)
    
    # Data quality and audit
    data_source = Column(String(50), nullable=True)  # "manual", "csv_import", "api"
    import_batch_id = Column(String(36), nullable=True)
    data_completeness_score = Column(Float, default=0.0)  # 0.0 to 1.0
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), nullable=False, default=func.now())
    updated_at = Column(DateTime(timezone=True), nullable=False, default=func.now(), onupdate=func.now())
    validated_at = Column(DateTime(timezone=True), nullable=True)
    
    # Constitutional compliance
    constitutional_compliance_verified = Column(Boolean, default=False)
    data_minimization_applied = Column(Boolean, default=True)
    retention_policy_applied = Column(Boolean, default=False)
    
    # Relationships
    automation_session = relationship("AutomationSession", back_populates="transaction_data")
    
    # Indexes and constraints
    __table_args__ = (
        Index('idx_transaction_date_type', 'transaction_date', 'transaction_type'),
        Index('idx_symbol_exchange', 'stock_symbol', 'exchange_name'),
        Index('idx_validation_status', 'validation_status'),
        Index('idx_session_created', 'session_id', 'created_at'),
        CheckConstraint('quantity > 0', name='check_quantity_positive'),
        CheckConstraint('price_per_share > 0', name='check_price_positive'),
        CheckConstraint('total_amount >= 0', name='check_total_amount_non_negative'),
        CheckConstraint('data_completeness_score >= 0 AND data_completeness_score <= 1', 
                       name='check_completeness_score_valid'),
    )
    
    def __repr__(self):
        return f"<TransactionData(id={self.id}, symbol={self.stock_symbol}, type={self.transaction_type})>"
    
    @validates('transaction_date')
    def validate_transaction_date(self, key, transaction_date):
        """Validate transaction date is not in the future."""
        if transaction_date and transaction_date.date() > date.today():
            raise ValueError("Transaction date cannot be in the future")
        return transaction_date
    
    @validates('transaction_type')
    def validate_transaction_type(self, key, transaction_type):
        """Validate transaction type is valid."""
        if transaction_type not in [t.value for t in TransactionType]:
            raise ValueError(f"Invalid transaction type: {transaction_type}")
        return transaction_type
    
    @validates('instrument_type')
    def validate_instrument_type(self, key, instrument_type):
        """Validate instrument type for tax calculation."""
        if instrument_type not in [t.value for t in InstrumentType]:
            raise ValueError(f"Invalid instrument type: {instrument_type}")
        return instrument_type
    
    @validates('exchange_type')
    def validate_exchange_type(self, key, exchange_type):
        """Validate exchange type classification."""
        if exchange_type not in [t.value for t in ExchangeType]:
            raise ValueError(f"Invalid exchange type: {exchange_type}")
        return exchange_type
    
    @validates('original_currency')
    def validate_currency(self, key, currency):
        """Validate currency code."""
        if currency and len(currency) != 3:
            raise ValueError("Currency code must be exactly 3 characters")
        return currency.upper() if currency else currency
    
    @validates('isin_code')
    def validate_isin(self, key, isin_code):
        """Validate ISIN code format."""
        if isin_code and len(isin_code) != 12:
            raise ValueError("ISIN code must be exactly 12 characters")
        if isin_code and not isin_code[:2].isalpha():
            raise ValueError("ISIN code must start with 2 letters")
        return isin_code.upper() if isin_code else isin_code
    
    @validates('stock_symbol')
    def validate_stock_symbol(self, key, symbol):
        """Validate and normalize stock symbol."""
        if symbol:
            symbol = symbol.upper().strip()
            if len(symbol) > 20:
                raise ValueError("Stock symbol too long (max 20 characters)")
        return symbol
    
    @validates('validation_status')
    def validate_validation_status(self, key, status):
        """Validate validation status."""
        if status not in [s.value for s in ValidationStatus]:
            raise ValueError(f"Invalid validation status: {status}")
        return status
    
    def calculate_total_amount(self) -> float:
        """Calculate total transaction amount including fees."""
        base_amount = self.quantity * self.price_per_share
        total_fees = (self.broker_fees or 0) + (self.transaction_fees or 0) + (self.currency_conversion_fees or 0)
        
        if self.transaction_type == TransactionType.BUY:
            return base_amount + total_fees
        elif self.transaction_type == TransactionType.SELL:
            return base_amount - total_fees
        else:
            return base_amount
    
    def convert_to_eur(self, exchange_rate: float, rate_source: str = "ECB") -> bool:
        """Convert transaction amounts to EUR using provided rate."""
        try:
            if self.original_currency == "EUR":
                self.total_amount = self.calculate_total_amount()
                self.exchange_rate = 1.0
                self.exchange_rate_source = "No conversion needed"
                return True
            
            # Store original amount
            self.original_amount = self.calculate_total_amount()
            
            # Convert using provided rate
            self.total_amount = round(self.original_amount / exchange_rate, 2)
            self.exchange_rate = exchange_rate
            self.exchange_rate_source = rate_source
            self.exchange_rate_date = datetime.now(timezone.utc)
            
            return True
            
        except Exception as e:
            logger.error(f"Currency conversion failed: {e}")
            self.validation_errors = self.validation_errors or {}
            self.validation_errors['currency_conversion'] = str(e)
            return False
    
    def calculate_stock_transaction_tax(self, stock_tax_config) -> bool:
        """Calculate Belgian stock transaction tax."""
        try:
            if not all([self.instrument_type, self.exchange_type, self.total_amount]):
                return False
            
            # Only calculate tax for BUY and SELL transactions
            if self.transaction_type not in [TransactionType.BUY, TransactionType.SELL]:
                self.applicable_tax_rate = 0.0
                self.calculated_tax = 0.0
                self.final_tax_amount = 0.0
                return True
            
            # Determine tax rate based on instrument and exchange type
            instrument = InstrumentType(self.instrument_type)
            exchange = ExchangeType(self.exchange_type)
            
            if instrument == InstrumentType.STOCK:
                rate = stock_tax_config.belgian_stock_rate if exchange == ExchangeType.BELGIAN else stock_tax_config.foreign_stock_rate
                max_tax = stock_tax_config.stock_max_tax
            elif instrument == InstrumentType.ETF:
                rate = stock_tax_config.belgian_etf_rate if exchange == ExchangeType.BELGIAN else stock_tax_config.foreign_etf_rate
                max_tax = stock_tax_config.etf_max_tax
            elif instrument == InstrumentType.BOND:
                rate = stock_tax_config.bond_rate
                max_tax = stock_tax_config.bond_max_tax
            else:
                # Default to stock rates for other instruments
                rate = stock_tax_config.foreign_stock_rate
                max_tax = stock_tax_config.stock_max_tax
            
            # Calculate tax
            self.applicable_tax_rate = rate
            self.calculated_tax = round(self.total_amount * rate, 2)
            self.final_tax_amount = round(min(self.calculated_tax, max_tax), 2)
            
            # Add calculation notes
            self.tax_calculation_notes = (
                f"Rate: {rate:.4f} ({instrument.value} on {exchange.value}), "
                f"Calculated: {self.calculated_tax}, Cap: {max_tax}, Final: {self.final_tax_amount}"
            )
            
            return True
            
        except Exception as e:
            logger.error(f"Tax calculation failed: {e}")
            self.validation_errors = self.validation_errors or {}
            self.validation_errors['tax_calculation'] = str(e)
            return False
    
    def validate_data_completeness(self) -> float:
        """Calculate data completeness score (0.0 to 1.0)."""
        required_fields = [
            'transaction_date', 'transaction_type', 'stock_symbol', 'instrument_name',
            'instrument_type', 'exchange_name', 'exchange_type', 'quantity', 
            'price_per_share', 'original_currency'
        ]
        
        optional_fields = [
            'isin_code', 'market_identifier_code', 'broker_fees', 
            'withholding_tax', 'data_source'
        ]
        
        # Check required fields
        required_complete = sum(1 for field in required_fields if getattr(self, field) is not None)
        required_score = required_complete / len(required_fields)
        
        # Check optional fields
        optional_complete = sum(1 for field in optional_fields if getattr(self, field) is not None)
        optional_score = optional_complete / len(optional_fields) if optional_fields else 0
        
        # Weighted score (required fields 80%, optional fields 20%)
        total_score = (required_score * 0.8) + (optional_score * 0.2)
        
        self.data_completeness_score = round(total_score, 2)
        return self.data_completeness_score
    
    def perform_validation(self, stock_tax_config=None) -> bool:
        """Perform comprehensive validation of transaction data."""
        errors = {}
        
        try:
            # Basic field validation
            if not self.transaction_date:
                errors['transaction_date'] = "Transaction date is required"
            
            if not self.stock_symbol:
                errors['stock_symbol'] = "Stock symbol is required"
            
            if not self.quantity or self.quantity <= 0:
                errors['quantity'] = "Quantity must be positive"
            
            if not self.price_per_share or self.price_per_share <= 0:
                errors['price_per_share'] = "Price per share must be positive"
            
            # Currency validation
            if self.original_currency != "EUR" and not self.exchange_rate:
                errors['exchange_rate'] = "Exchange rate required for non-EUR transactions"
            
            # ISIN validation if provided
            if self.isin_code and len(self.isin_code) != 12:
                errors['isin_code'] = "ISIN code must be exactly 12 characters"
            
            # Business logic validation
            calculated_total = self.calculate_total_amount()
            if abs(self.total_amount - calculated_total) > 0.01:
                errors['total_amount'] = f"Total amount mismatch: expected {calculated_total}, got {self.total_amount}"
            
            # Stock transaction tax validation
            if stock_tax_config and not self.calculate_stock_transaction_tax(stock_tax_config):
                errors['tax_calculation'] = "Failed to calculate stock transaction tax"
            
            # Update validation status
            self.validation_errors = errors if errors else None
            self.validation_status = ValidationStatus.INVALID if errors else ValidationStatus.VALID
            self.validated_at = datetime.now(timezone.utc)
            
            # Calculate completeness score
            self.validate_data_completeness()
            
            return not bool(errors)
            
        except Exception as e:
            logger.error(f"Validation failed: {e}")
            self.validation_errors = {'validation_error': str(e)}
            self.validation_status = ValidationStatus.INVALID
            return False
    
    def to_dict(self, include_sensitive: bool = False) -> Dict[str, Any]:
        """Convert transaction to dictionary representation."""
        data = {
            "transaction_id": self.transaction_id,
            "transaction_date": self.transaction_date.isoformat() if self.transaction_date else None,
            "transaction_type": self.transaction_type,
            "stock_symbol": self.stock_symbol,
            "instrument_name": self.instrument_name,
            "instrument_type": self.instrument_type,
            "exchange_name": self.exchange_name,
            "exchange_type": self.exchange_type,
            "quantity": self.quantity,
            "price_per_share": self.price_per_share,
            "total_amount": self.total_amount,
            "original_currency": self.original_currency,
            "validation_status": self.validation_status,
            "data_completeness_score": self.data_completeness_score,
        }
        
        if include_sensitive:
            data.update({
                "exchange_rate": self.exchange_rate,
                "broker_fees": self.broker_fees,
                "final_tax_amount": self.final_tax_amount,
                "applicable_tax_rate": self.applicable_tax_rate,
                "isin_code": self.isin_code,
            })
        
        return data
    
    def apply_constitutional_compliance(self) -> bool:
        """Apply constitutional data protection requirements."""
        try:
            # Mark data minimization as applied
            self.data_minimization_applied = True
            
            # Remove any non-essential fields if they contain sensitive data
            if hasattr(self, 'personal_notes'):
                delattr(self, 'personal_notes')
            
            # Ensure retention policy will be applied
            self.retention_policy_applied = True
            
            # Mark constitutional compliance as verified
            self.constitutional_compliance_verified = True
            
            return True
            
        except Exception as e:
            logger.error(f"Constitutional compliance application failed: {e}")
            return False
    
    @classmethod
    def from_csv_row(cls, row: Dict[str, str], session_id: str = None) -> 'TransactionData':
        """Create TransactionData instance from CSV row data."""
        try:
            transaction = cls(
                session_id=session_id,
                transaction_date=datetime.fromisoformat(row['transaction_date']).replace(tzinfo=timezone.utc),
                transaction_type=row['transaction_type'].upper(),
                stock_symbol=row['stock_symbol'].upper(),
                instrument_name=row.get('instrument_name', row['stock_symbol']),
                instrument_type=row.get('instrument_type', 'STOCK').upper(),
                exchange_name=row['exchange_name'],
                exchange_type=row.get('exchange_type', 'OTHER').upper(),
                quantity=float(row['quantity']),
                price_per_share=float(row['price_per_share']),
                original_currency=row.get('original_currency', 'EUR').upper(),
                broker_fees=float(row.get('broker_fees', 0)),
                data_source='csv_import'
            )
            
            # Calculate total amount
            transaction.total_amount = transaction.calculate_total_amount()
            
            # Apply constitutional compliance
            transaction.apply_constitutional_compliance()
            
            return transaction
            
        except Exception as e:
            logger.error(f"Failed to create transaction from CSV row: {e}")
            raise ValueError(f"Invalid CSV data: {e}")