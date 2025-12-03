"""
Stock Transaction Tax models for Belgian Tax Form Browser Automation.

Defines database schema specifically for stock transaction tax with currency
conversion, instrument classification, and tax calculation support.
"""

from datetime import datetime, timezone
from typing import Optional, Dict, Any, List
from enum import Enum
import json
import logging

from sqlalchemy import (
    Column, Integer, String, Text, DateTime, Boolean, ForeignKey,
    JSON, Float, Index, UniqueConstraint, CheckConstraint
)
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship, validates
from sqlalchemy.sql import func

from . import Base, SessionStatus

logger = logging.getLogger(__name__)


class InstrumentType(str, Enum):
    """Instrument type enumeration for stock transactions."""
    STOCK = "STOCK"
    ETF = "ETF" 
    BOND = "BOND"
    WARRANT = "WARRANT"
    OPTION = "OPTION"
    FUND = "FUND"


class ExchangeType(str, Enum):
    """Exchange classification enumeration."""
    BELGIAN = "BELGIAN"
    US = "US"
    EUROPEAN = "EUROPEAN"
    ASIAN = "ASIAN"
    OTHER = "OTHER"


class Currency(str, Enum):
    """Supported currency enumeration."""
    EUR = "EUR"
    USD = "USD"
    GBP = "GBP"
    JPY = "JPY"
    CHF = "CHF"
    CAD = "CAD"
    AUD = "AUD"


class TaxCalculationStatus(str, Enum):
    """Tax calculation status enumeration."""
    PENDING = "PENDING"
    CALCULATED = "CALCULATED"
    VALIDATED = "VALIDATED"
    ERROR = "ERROR"


class StockTransaction(Base):
    """
    Stock transaction model for Belgian stock transaction tax.
    
    Stores transaction details, currency conversion, and tax calculations.
    """
    __tablename__ = "stock_transactions"
    
    # Primary identification
    id = Column(Integer, primary_key=True, autoincrement=True)
    transaction_id = Column(String(36), unique=True, nullable=False, index=True)
    session_id = Column(Integer, ForeignKey("automation_sessions.id", ondelete="CASCADE"), nullable=True)
    
    # Transaction details
    transaction_date = Column(DateTime(timezone=True), nullable=False, index=True)
    instrument_type = Column(String(20), nullable=False, index=True)
    instrument_name = Column(String(255), nullable=False)
    isin_code = Column(String(12), nullable=True, index=True)  # International Securities ID
    
    # Exchange information
    exchange_name = Column(String(100), nullable=False)
    exchange_type = Column(String(20), nullable=False, index=True)
    mic_code = Column(String(4), nullable=True)  # Market Identifier Code
    
    # Transaction amounts
    quantity = Column(Float, nullable=False)
    unit_price = Column(Float, nullable=False)
    total_amount_original = Column(Float, nullable=False)  # In original currency
    original_currency = Column(String(3), nullable=False, index=True)
    
    # Currency conversion
    exchange_rate = Column(Float, nullable=True)  # Rate used for EUR conversion
    exchange_rate_date = Column(DateTime(timezone=True), nullable=True)
    exchange_rate_source = Column(String(50), nullable=True)  # ECB, Bank of Belgium, etc.
    total_amount_eur = Column(Float, nullable=True)  # Converted to EUR
    
    # Tax calculation
    applicable_tax_rate = Column(Float, nullable=True)  # Percentage (0.0035 = 0.35%)
    tax_base_amount = Column(Float, nullable=True)  # Amount on which tax is calculated  
    calculated_tax = Column(Float, nullable=True)  # Raw calculated tax
    max_tax_cap = Column(Float, nullable=True)  # Maximum tax for this instrument type
    final_tax_amount = Column(Float, nullable=True)  # Final tax (after applying caps)
    tax_calculation_status = Column(String(20), nullable=False, default="PENDING")
    
    # Declaration period
    tax_month = Column(String(2), nullable=True, index=True)  # "01" to "12"
    tax_year = Column(Integer, nullable=True, index=True)
    
    # Audit and compliance
    constitutional_compliance_verified = Column(Boolean, default=False)
    data_minimization_applied = Column(Boolean, default=False)
    encryption_applied = Column(Boolean, default=False)
    
    # Metadata
    created_at = Column(DateTime(timezone=True), nullable=False, default=func.now())
    updated_at = Column(DateTime(timezone=True), nullable=False, default=func.now(), onupdate=func.now())
    created_by = Column(String(100), nullable=False, default="system")
    
    # Processing metadata
    validation_errors = Column(JSON, nullable=True)
    processing_notes = Column(Text, nullable=True)
    
    # Relationships
    session = relationship("AutomationSession", foreign_keys=[session_id])
    declaration = relationship("StockTaxDeclaration", back_populates="transactions",
                             primaryjoin="and_(StockTransaction.tax_year==StockTaxDeclaration.tax_year, "
                                        "StockTransaction.tax_month==StockTaxDeclaration.tax_month)")
    
    # Constraints and indexes
    __table_args__ = (
        Index("idx_transaction_date", "transaction_date"),
        Index("idx_instrument_exchange", "instrument_type", "exchange_type"),
        Index("idx_tax_period", "tax_year", "tax_month"),
        Index("idx_currency_conversion", "original_currency", "exchange_rate_date"),
        CheckConstraint("quantity > 0", name="check_quantity_positive"),
        CheckConstraint("unit_price > 0", name="check_unit_price_positive"), 
        CheckConstraint("total_amount_original > 0", name="check_original_amount_positive"),
        CheckConstraint("exchange_rate > 0", name="check_exchange_rate_positive"),
        CheckConstraint("applicable_tax_rate >= 0 AND applicable_tax_rate <= 1", 
                       name="check_tax_rate_valid"),
    )
    
    @validates('isin_code')
    def validate_isin(self, key, isin_code):
        """Validate ISIN code format if provided."""
        if isin_code and len(isin_code) != 12:
            raise ValueError("ISIN code must be exactly 12 characters")
        if isin_code and not isin_code[:2].isalpha():
            raise ValueError("ISIN code must start with 2 letters")
        return isin_code.upper() if isin_code else None
    
    @validates('original_currency')
    def validate_currency(self, key, currency):
        """Validate currency code format."""
        if currency and len(currency) != 3:
            raise ValueError("Currency code must be exactly 3 characters")
        return currency.upper() if currency else currency
    
    @validates('tax_month')
    def validate_month(self, key, month):
        """Validate month is 01-12."""
        if month and month not in [f"{i:02d}" for i in range(1, 13)]:
            raise ValueError("Tax month must be 01-12")
        return month
    
    @validates('tax_year')
    def validate_year(self, key, year):
        """Validate tax year is reasonable."""
        if year:
            current_year = datetime.now().year
            if year < 2020 or year > current_year + 1:
                raise ValueError(f"Tax year must be between 2020 and {current_year + 1}")
        return year
    
    def convert_to_eur(self, exchange_rate: float, rate_date: datetime, source: str = "ECB") -> bool:
        """Convert original currency amount to EUR using provided rate."""
        try:
            if self.original_currency == "EUR":
                self.total_amount_eur = self.total_amount_original
                self.exchange_rate = 1.0
                self.exchange_rate_date = self.transaction_date
                self.exchange_rate_source = "No conversion needed"
            else:
                self.total_amount_eur = round(self.total_amount_original / exchange_rate, 2)
                self.exchange_rate = exchange_rate
                self.exchange_rate_date = rate_date
                self.exchange_rate_source = source
            
            return True
        except Exception as e:
            logger.error(f"Currency conversion failed: {e}")
            return False
    
    def calculate_tax(self, stock_tax_config) -> bool:
        """Calculate stock transaction tax based on instrument type and exchange."""
        try:
            if not all([self.instrument_type, self.exchange_type, self.total_amount_eur]):
                return False
            
            # Determine tax rate and cap based on instrument and exchange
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
            self.tax_base_amount = self.total_amount_eur
            self.calculated_tax = round(self.total_amount_eur * rate, 2)
            self.max_tax_cap = max_tax
            self.final_tax_amount = round(min(self.calculated_tax, max_tax), 2)
            self.tax_calculation_status = "CALCULATED"
            
            return True
            
        except Exception as e:
            logger.error(f"Tax calculation failed: {e}")
            self.tax_calculation_status = "ERROR"
            return False
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert transaction to dictionary."""
        return {
            "id": self.id,
            "transaction_id": self.transaction_id,
            "transaction_date": self.transaction_date.isoformat() if self.transaction_date else None,
            "instrument_type": self.instrument_type,
            "instrument_name": self.instrument_name,
            "isin_code": self.isin_code,
            "exchange_name": self.exchange_name,
            "exchange_type": self.exchange_type,
            "quantity": self.quantity,
            "unit_price": self.unit_price,
            "total_amount_original": self.total_amount_original,
            "original_currency": self.original_currency,
            "exchange_rate": self.exchange_rate,
            "total_amount_eur": self.total_amount_eur,
            "applicable_tax_rate": self.applicable_tax_rate,
            "final_tax_amount": self.final_tax_amount,
            "tax_month": self.tax_month,
            "tax_year": self.tax_year
        }


class CurrencyExchangeRate(Base):
    """
    Currency exchange rate model for historical rates.
    
    Stores daily exchange rates for currency conversion.
    """
    __tablename__ = "currency_exchange_rates"
    
    # Primary identification
    id = Column(Integer, primary_key=True, autoincrement=True)
    
    # Currency information
    from_currency = Column(String(3), nullable=False, index=True)
    to_currency = Column(String(3), nullable=False, default="EUR")
    exchange_rate = Column(Float, nullable=False)
    
    # Rate metadata
    rate_date = Column(DateTime(timezone=True), nullable=False, index=True)
    source = Column(String(50), nullable=False)  # ECB, Bank of Belgium, API, etc.
    
    # Quality indicators
    is_official = Column(Boolean, default=False)  # Official rate vs market rate
    is_interpolated = Column(Boolean, default=False)  # Calculated for missing dates
    confidence_score = Column(Float, default=1.0)  # 0-1 quality score
    
    # Metadata
    created_at = Column(DateTime(timezone=True), nullable=False, default=func.now())
    updated_at = Column(DateTime(timezone=True), nullable=False, default=func.now(), onupdate=func.now())
    
    # Constraints
    __table_args__ = (
        UniqueConstraint('from_currency', 'to_currency', 'rate_date', 'source', 
                        name='_currency_rate_unique'),
        Index("idx_currency_date", "from_currency", "rate_date"),
        CheckConstraint("exchange_rate > 0", name="check_rate_positive"),
        CheckConstraint("confidence_score >= 0 AND confidence_score <= 1", 
                       name="check_confidence_valid"),
    )
    
    @validates('from_currency', 'to_currency')
    def validate_currency_codes(self, key, currency):
        """Validate currency codes are 3 characters."""
        if not currency or len(currency) != 3:
            raise ValueError(f"{key} must be a 3-character currency code")
        return currency.upper()
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert rate to dictionary."""
        return {
            "from_currency": self.from_currency,
            "to_currency": self.to_currency, 
            "exchange_rate": self.exchange_rate,
            "rate_date": self.rate_date.isoformat(),
            "source": self.source,
            "is_official": self.is_official
        }


class StockTaxDeclaration(Base):
    """
    Stock transaction tax declaration model for monthly submissions.
    
    Aggregates transactions for monthly tax declaration to Belgian authorities.
    """
    __tablename__ = "stock_tax_declarations"
    
    # Primary identification
    id = Column(Integer, primary_key=True, autoincrement=True)
    declaration_id = Column(String(36), unique=True, nullable=False, index=True)
    
    # Declaration period
    tax_month = Column(String(2), nullable=False, index=True)
    tax_year = Column(Integer, nullable=False, index=True)
    
    # Declaration totals
    total_transactions = Column(Integer, default=0)
    total_transaction_amount_eur = Column(Float, default=0.0)
    total_tax_amount = Column(Float, default=0.0)
    
    # Breakdown by instrument type
    stock_transactions = Column(Integer, default=0)
    stock_amount_eur = Column(Float, default=0.0)
    stock_tax_amount = Column(Float, default=0.0)
    
    etf_transactions = Column(Integer, default=0)
    etf_amount_eur = Column(Float, default=0.0)
    etf_tax_amount = Column(Float, default=0.0)
    
    bond_transactions = Column(Integer, default=0)
    bond_amount_eur = Column(Float, default=0.0)
    bond_tax_amount = Column(Float, default=0.0)
    
    # Breakdown by exchange type
    belgian_exchange_amount = Column(Float, default=0.0)
    belgian_exchange_tax = Column(Float, default=0.0)
    foreign_exchange_amount = Column(Float, default=0.0)
    foreign_exchange_tax = Column(Float, default=0.0)
    
    # Status and submission
    status = Column(String(20), nullable=False, default="DRAFT")
    created_at = Column(DateTime(timezone=True), nullable=False, default=func.now())
    submitted_at = Column(DateTime(timezone=True), nullable=True)
    
    # Government interaction
    submission_reference = Column(String(100), nullable=True)
    confirmation_number = Column(String(50), nullable=True)
    government_response = Column(JSON, nullable=True)
    payment_reference = Column(String(100), nullable=True)
    
    # Constitutional compliance
    constitutional_compliance_verified = Column(Boolean, default=False)
    data_retention_applied = Column(Boolean, default=False)
    
    # Relationships
    transactions = relationship("StockTransaction", back_populates="declaration",
                              primaryjoin="and_(StockTaxDeclaration.tax_year==StockTransaction.tax_year, "
                                        "StockTaxDeclaration.tax_month==StockTransaction.tax_month)")
    
    # Constraints
    __table_args__ = (
        UniqueConstraint('tax_year', 'tax_month', name='_declaration_period_unique'),
        Index("idx_declaration_status", "status", "tax_year", "tax_month"),
        CheckConstraint("total_transactions >= 0", name="check_transaction_count"),
        CheckConstraint("total_tax_amount >= 0", name="check_total_tax_positive"),
    )
    
    def add_transaction(self, transaction: StockTransaction) -> bool:
        """Add a transaction to this declaration's totals."""
        try:
            if not transaction.final_tax_amount or not transaction.total_amount_eur:
                return False
            
            # Update totals
            self.total_transactions += 1
            self.total_transaction_amount_eur += transaction.total_amount_eur
            self.total_tax_amount += transaction.final_tax_amount
            
            # Update by instrument type
            instrument = InstrumentType(transaction.instrument_type)
            exchange = ExchangeType(transaction.exchange_type)
            
            if instrument == InstrumentType.STOCK:
                self.stock_transactions += 1
                self.stock_amount_eur += transaction.total_amount_eur
                self.stock_tax_amount += transaction.final_tax_amount
            elif instrument == InstrumentType.ETF:
                self.etf_transactions += 1
                self.etf_amount_eur += transaction.total_amount_eur
                self.etf_tax_amount += transaction.final_tax_amount
            elif instrument == InstrumentType.BOND:
                self.bond_transactions += 1
                self.bond_amount_eur += transaction.total_amount_eur
                self.bond_tax_amount += transaction.final_tax_amount
            
            # Update by exchange type
            if exchange == ExchangeType.BELGIAN:
                self.belgian_exchange_amount += transaction.total_amount_eur
                self.belgian_exchange_tax += transaction.final_tax_amount
            else:
                self.foreign_exchange_amount += transaction.total_amount_eur
                self.foreign_exchange_tax += transaction.final_tax_amount
                
            return True
            
        except Exception as e:
            logger.error(f"Failed to add transaction to declaration: {e}")
            return False
    
    def calculate_totals(self) -> None:
        """Recalculate all totals from associated transactions."""
        # Reset all totals
        self.total_transactions = 0
        self.total_transaction_amount_eur = 0.0
        self.total_tax_amount = 0.0
        
        self.stock_transactions = 0
        self.stock_amount_eur = 0.0
        self.stock_tax_amount = 0.0
        
        self.etf_transactions = 0
        self.etf_amount_eur = 0.0
        self.etf_tax_amount = 0.0
        
        self.bond_transactions = 0
        self.bond_amount_eur = 0.0
        self.bond_tax_amount = 0.0
        
        self.belgian_exchange_amount = 0.0
        self.belgian_exchange_tax = 0.0
        self.foreign_exchange_amount = 0.0
        self.foreign_exchange_tax = 0.0
        
        # Recalculate from transactions
        for transaction in self.transactions:
            self.add_transaction(transaction)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert declaration to dictionary."""
        return {
            "id": self.id,
            "declaration_id": self.declaration_id,
            "tax_month": self.tax_month,
            "tax_year": self.tax_year,
            "status": self.status,
            "total_transactions": self.total_transactions,
            "total_transaction_amount_eur": self.total_transaction_amount_eur,
            "total_tax_amount": self.total_tax_amount,
            "stock_summary": {
                "transactions": self.stock_transactions,
                "amount_eur": self.stock_amount_eur,
                "tax_amount": self.stock_tax_amount
            },
            "etf_summary": {
                "transactions": self.etf_transactions,
                "amount_eur": self.etf_amount_eur,
                "tax_amount": self.etf_tax_amount
            },
            "bond_summary": {
                "transactions": self.bond_transactions,
                "amount_eur": self.bond_amount_eur,
                "tax_amount": self.bond_tax_amount
            },
            "exchange_summary": {
                "belgian": {
                    "amount_eur": self.belgian_exchange_amount,
                    "tax_amount": self.belgian_exchange_tax
                },
                "foreign": {
                    "amount_eur": self.foreign_exchange_amount,
                    "tax_amount": self.foreign_exchange_tax
                }
            },
            "submitted_at": self.submitted_at.isoformat() if self.submitted_at else None,
            "confirmation_number": self.confirmation_number
        }