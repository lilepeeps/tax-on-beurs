"""
SQLAlchemy models for Belgian Tax Form Browser Automation.

Defines database schema for transaction data, automation sessions, user sessions,
and audit entries with proper relationships and encryption support.
"""

from datetime import datetime, timezone
from typing import Optional, Dict, Any, List
from enum import Enum as PyEnum
import json
import logging

from sqlalchemy import (
    Column, Integer, String, Text, DateTime, Boolean, ForeignKey,
    JSON, Float, LargeBinary, Index, UniqueConstraint, CheckConstraint,
    Enum
)
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship, validates
from sqlalchemy.sql import func

logger = logging.getLogger(__name__)

Base = declarative_base()


class SessionStatus(str, PyEnum):
    """Automation session status enumeration."""
    PENDING = "PENDING"
    RUNNING = "RUNNING" 
    COMPLETED = "COMPLETED"


class TransactionStatus(str, PyEnum):
    """Transaction processing status enumeration."""
    PENDING = "PENDING"
    PROCESSING = "PROCESSING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


class TransactionType(str, PyEnum):
    """Transaction type enumeration for Belgian tax forms."""
    INCOME_TAX = "INCOME_TAX"
    VAT_RETURN = "VAT_RETURN"
    CORPORATE_TAX = "CORPORATE_TAX"
    WITHHOLDING_TAX = "WITHHOLDING_TAX"
    PROPERTY_TAX = "PROPERTY_TAX"
    OTHER = "OTHER"


class AuditEventType(str, PyEnum):
    """Audit event type enumeration."""
    SESSION_START = "SESSION_START"
    SESSION_END = "SESSION_END"
    FORM_SUBMIT = "FORM_SUBMIT"
    DATA_ACCESS = "DATA_ACCESS"
    DATA_MODIFY = "DATA_MODIFY"
    AUTHENTICATION = "AUTHENTICATION"
    ERROR = "ERROR"
    SECURITY_EVENT = "SECURITY_EVENT"


class TransactionData(Base):
    """
    Transaction data model for Belgian tax form information.
    
    Stores encrypted tax data, validation results, and processing metadata.
    """
    __tablename__ = "transaction_data"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    session_id = Column(Integer, ForeignKey("automation_sessions.id", ondelete="CASCADE"), nullable=False)
    
    # Transaction metadata
    transaction_type = Column(String(50), nullable=False, index=True)
    form_reference = Column(String(100), nullable=False, index=True)
    tax_year = Column(Integer, nullable=False, index=True)
    
    # Encrypted data fields
    encrypted_form_data = Column(Text, nullable=False)  # JSON data encrypted with Fernet
    encrypted_personal_data = Column(Text, nullable=True)  # PII encrypted separately
    
    # Validation and processing
    validation_status = Column(String(20), nullable=False, default="PENDING")
    validation_errors = Column(JSON, nullable=True)
    form_checksum = Column(String(64), nullable=False)  # SHA-256 of original data
    
    # Audit trail
    created_at = Column(DateTime(timezone=True), nullable=False, default=func.now())
    updated_at = Column(DateTime(timezone=True), nullable=False, default=func.now(), onupdate=func.now())
    created_by = Column(String(100), nullable=False)
    
    # Processing metadata
    processing_duration = Column(Float, nullable=True)  # Seconds
    retry_count = Column(Integer, nullable=False, default=0)
    last_error = Column(Text, nullable=True)
    
    # Relationships
    session = relationship("AutomationSession", back_populates="transaction_data")
    
    # Constraints
    __table_args__ = (
        Index("idx_transaction_type_year", "transaction_type", "tax_year"),
        Index("idx_session_created", "session_id", "created_at"),
        CheckConstraint("retry_count >= 0", name="check_retry_count_positive"),
        CheckConstraint("processing_duration >= 0", name="check_duration_positive"),
        CheckConstraint("validation_status IN ('PENDING', 'VALID', 'INVALID', 'ERROR')", 
                       name="check_validation_status"),
    )
    
    @validates('transaction_type')
    def validate_transaction_type(self, key, transaction_type):
        """Validate transaction type against allowed values."""
        if transaction_type not in [t.value for t in TransactionType]:
            raise ValueError(f"Invalid transaction type: {transaction_type}")
        return transaction_type
    
    @validates('tax_year')
    def validate_tax_year(self, key, tax_year):
        """Validate tax year is reasonable."""
        current_year = datetime.now().year
        if tax_year < 2000 or tax_year > current_year + 1:
            raise ValueError(f"Invalid tax year: {tax_year}")
        return tax_year
    
    def to_dict(self, include_encrypted=False) -> Dict[str, Any]:
        """Convert model to dictionary representation."""
        data = {
            "id": self.id,
            "session_id": self.session_id,
            "transaction_type": self.transaction_type,
            "form_reference": self.form_reference,
            "tax_year": self.tax_year,
            "validation_status": self.validation_status,
            "validation_errors": self.validation_errors,
            "form_checksum": self.form_checksum,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
            "created_by": self.created_by,
            "processing_duration": self.processing_duration,
            "retry_count": self.retry_count,
            "last_error": self.last_error,
        }
        
        if include_encrypted:
            data.update({
                "encrypted_form_data": self.encrypted_form_data,
                "encrypted_personal_data": self.encrypted_personal_data,
            })
        
        return data


class CurrencyExchange(Base):
    """Model for storing currency exchange rates for stock transactions."""
    __tablename__ = 'currency_exchanges'
    
    # Primary identification
    id = Column(Integer, primary_key=True, autoincrement=True)
    
    # Currency information
    from_currency = Column(String(3), nullable=False)  # Original currency (USD, GBP, etc.)
    to_currency = Column(String(3), nullable=False, default="EUR")  # Target currency (always EUR)
    exchange_rate = Column(Float, nullable=False)  # Rate for conversion
    
    # Rate metadata
    rate_date = Column(DateTime(timezone=True), nullable=False)  # Date the rate applies to
    source = Column(String(50))  # ECB, Bank of Belgium, etc.
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # Indexes for performance
    __table_args__ = (
        Index('idx_currency_date', 'from_currency', 'to_currency', 'rate_date'),
        UniqueConstraint('from_currency', 'to_currency', 'rate_date', 'source', name='_currency_rate_uc'),
    )
    
    def __repr__(self):
        return f"<CurrencyExchange({self.from_currency}/{self.to_currency}={self.exchange_rate} on {self.rate_date})>"
    
    @validates('from_currency', 'to_currency')
    def validate_currency_codes(self, key, currency):
        """Validate currency codes are 3 characters."""
        if not currency or len(currency) != 3:
            raise ValueError(f"{key} must be a 3-character currency code")
        return currency.upper()
    
    @validates('exchange_rate')
    def validate_rate(self, key, rate):
        """Validate exchange rate is positive."""
        if rate <= 0:
            raise ValueError("Exchange rate must be positive")
        return rate


class StockTransactionTaxDeclaration(Base):
    """Model for tracking monthly stock transaction tax declarations."""
    __tablename__ = 'stock_tax_declarations'
    
    # Primary identification
    id = Column(Integer, primary_key=True, autoincrement=True)
    declaration_id = Column(String(36), unique=True, nullable=False)
    
    # Declaration period
    tax_month = Column(String(2), nullable=False)  # "01" to "12"
    tax_year = Column(Integer, nullable=False)
    
    # Declaration totals
    total_transactions = Column(Integer, default=0)
    total_transaction_amount = Column(Float, default=0.0)  # Total EUR amount of transactions
    total_tax_amount = Column(Float, default=0.0)  # Total tax owed
    
    # Breakdown by instrument type
    stock_transactions = Column(Integer, default=0)
    stock_tax_amount = Column(Float, default=0.0)
    etf_transactions = Column(Integer, default=0)
    etf_tax_amount = Column(Float, default=0.0)
    bond_transactions = Column(Integer, default=0)
    bond_tax_amount = Column(Float, default=0.0)
    
    # Status and timestamps
    status = Column(Enum(TransactionStatus), default=TransactionStatus.PENDING)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    submitted_at = Column(DateTime(timezone=True))
    
    # Government response
    confirmation_number = Column(String(50))
    government_response = Column(JSON)
    
    # Constitutional compliance
    constitutional_compliance_verified = Column(Boolean, default=False)
    
    # Indexes
    __table_args__ = (
        Index('idx_tax_period_status', 'tax_year', 'tax_month', 'status'),
        UniqueConstraint('tax_year', 'tax_month', name='_tax_period_uc'),
    )
    
    def __repr__(self):
        return f"<StockTaxDeclaration({self.tax_year}-{self.tax_month}, status={self.status})>"
    
    @validates('tax_month')
    def validate_month(self, key, month):
        """Validate month is 01-12."""
        if month not in [f"{i:02d}" for i in range(1, 13)]:
            raise ValueError("Tax month must be 01-12")
        return month
    
    @validates('tax_year')
    def validate_year(self, key, year):
        """Validate tax year is reasonable."""
        current_year = datetime.now().year
        if year < 2020 or year > current_year + 1:
            raise ValueError(f"Tax year must be between 2020 and {current_year + 1}")
        return year
    
    def add_transaction(self, transaction: TransactionData):
        """Add a transaction to this declaration's totals."""
        if not transaction.final_tax_amount or not transaction.total_amount_eur:
            return
        
        # Update totals
        self.total_transactions += 1
        self.total_transaction_amount += transaction.total_amount_eur
        self.total_tax_amount += transaction.final_tax_amount
        
        # Update by instrument type
        if transaction.instrument_type == InstrumentType.STOCK:
            self.stock_transactions += 1
            self.stock_tax_amount += transaction.final_tax_amount
        elif transaction.instrument_type == InstrumentType.ETF:
            self.etf_transactions += 1
            self.etf_tax_amount += transaction.final_tax_amount
        elif transaction.instrument_type == InstrumentType.BOND:
            self.bond_transactions += 1
            self.bond_tax_amount += transaction.final_tax_amount


class AutomationSession(Base):
    """
    Automation session model for tracking browser automation workflows.
    
    Manages session lifecycle, browser state, and processing metadata.
    """
    __tablename__ = "automation_sessions"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    
    # Session identification
    session_token = Column(String(128), nullable=False, unique=True, index=True)
    user_session_id = Column(Integer, ForeignKey("user_sessions.id", ondelete="CASCADE"), nullable=False)
    
    # Session metadata
    status = Column(String(20), nullable=False, default="PENDING", index=True)
    target_form = Column(String(100), nullable=False)
    browser_session_id = Column(String(128), nullable=True)  # Playwright session ID
    
    # Configuration
    automation_config = Column(JSON, nullable=False)  # Automation parameters
    form_mappings = Column(JSON, nullable=False)  # Form field mappings
    
    # Processing tracking
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=func.now())
    
    # Results and metrics
    total_transactions = Column(Integer, nullable=False, default=0)
    successful_transactions = Column(Integer, nullable=False, default=0)
    failed_transactions = Column(Integer, nullable=False, default=0)
    
    # Error handling
    error_message = Column(Text, nullable=True)
    error_details = Column(JSON, nullable=True)
    
    # Performance metrics
    total_duration = Column(Float, nullable=True)  # Total session duration in seconds
    avg_transaction_duration = Column(Float, nullable=True)
    
    # Relationships
    user_session = relationship("UserSession", back_populates="automation_sessions")
    transaction_data = relationship("TransactionData", back_populates="session", cascade="all, delete-orphan")
    audit_entries = relationship("AuditEntry", back_populates="session", cascade="all, delete-orphan")
    
    # Constraints
    __table_args__ = (
        Index("idx_status_created", "status", "created_at"),
        Index("idx_user_session_status", "user_session_id", "status"),
        CheckConstraint("total_transactions >= 0", name="check_total_transactions_positive"),
        CheckConstraint("successful_transactions >= 0", name="check_successful_positive"),
        CheckConstraint("failed_transactions >= 0", name="check_failed_positive"),
        CheckConstraint("successful_transactions + failed_transactions <= total_transactions", 
                       name="check_transaction_counts"),
        CheckConstraint("status IN ('PENDING', 'RUNNING', 'COMPLETED', 'FAILED', 'CANCELLED')", 
                       name="check_session_status"),
    )
    
    @validates('status')
    def validate_status(self, key, status):
        """Validate session status against allowed values."""
        if status not in [s.value for s in SessionStatus]:
            raise ValueError(f"Invalid session status: {status}")
        return status
    
    def update_transaction_counts(self) -> None:
        """Update transaction count statistics from related data."""
        self.total_transactions = len(self.transaction_data)
        self.successful_transactions = len([
            t for t in self.transaction_data 
            if t.validation_status == "VALID"
        ])
        self.failed_transactions = len([
            t for t in self.transaction_data 
            if t.validation_status in ("INVALID", "ERROR")
        ])
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert model to dictionary representation."""
        return {
            "id": self.id,
            "session_token": self.session_token,
            "user_session_id": self.user_session_id,
            "status": self.status,
            "target_form": self.target_form,
            "browser_session_id": self.browser_session_id,
            "automation_config": self.automation_config,
            "form_mappings": self.form_mappings,
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "total_transactions": self.total_transactions,
            "successful_transactions": self.successful_transactions,
            "failed_transactions": self.failed_transactions,
            "error_message": self.error_message,
            "error_details": self.error_details,
            "total_duration": self.total_duration,
            "avg_transaction_duration": self.avg_transaction_duration,
        }


class UserSession(Base):
    """
    User session model for tracking user interactions and authentication.
    
    Manages session lifecycle, user context, and security metadata.
    """
    __tablename__ = "user_sessions"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    
    # Session identification
    session_id = Column(String(128), nullable=False, unique=True, index=True)
    ip_address = Column(String(45), nullable=False)  # IPv6 compatible
    user_agent = Column(String(500), nullable=False)
    
    # Session state
    is_active = Column(Boolean, nullable=False, default=True, index=True)
    last_activity = Column(DateTime(timezone=True), nullable=False, default=func.now())
    created_at = Column(DateTime(timezone=True), nullable=False, default=func.now())
    expires_at = Column(DateTime(timezone=True), nullable=False)
    
    # Security tracking
    login_attempts = Column(Integer, nullable=False, default=0)
    security_warnings = Column(Integer, nullable=False, default=0)
    last_security_check = Column(DateTime(timezone=True), nullable=True)
    
    # Session metadata
    session_metadata = Column(JSON, nullable=True)  # Additional session context
    
    # Relationships
    automation_sessions = relationship("AutomationSession", back_populates="user_session", 
                                     cascade="all, delete-orphan")
    audit_entries = relationship("AuditEntry", back_populates="user_session")
    
    # Constraints
    __table_args__ = (
        Index("idx_active_expires", "is_active", "expires_at"),
        Index("idx_last_activity", "last_activity"),
        CheckConstraint("login_attempts >= 0", name="check_login_attempts_positive"),
        CheckConstraint("security_warnings >= 0", name="check_security_warnings_positive"),
        CheckConstraint("expires_at > created_at", name="check_expires_after_created"),
    )
    
    def is_expired(self) -> bool:
        """Check if session has expired."""
        return datetime.now(timezone.utc) > self.expires_at
    
    def refresh_activity(self) -> None:
        """Update last activity timestamp."""
        self.last_activity = datetime.now(timezone.utc)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert model to dictionary representation."""
        return {
            "id": self.id,
            "session_id": self.session_id,
            "ip_address": self.ip_address,
            "user_agent": self.user_agent,
            "is_active": self.is_active,
            "last_activity": self.last_activity.isoformat() if self.last_activity else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "expires_at": self.expires_at.isoformat() if self.expires_at else None,
            "login_attempts": self.login_attempts,
            "security_warnings": self.security_warnings,
            "last_security_check": self.last_security_check.isoformat() if self.last_security_check else None,
            "session_metadata": self.session_metadata,
        }


class AuditEntry(Base):
    """
    Audit entry model for tracking all system events and security logs.
    
    Provides comprehensive audit trail for compliance and security monitoring.
    """
    __tablename__ = "audit_entries"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    
    # Event identification
    event_type = Column(String(50), nullable=False, index=True)
    event_category = Column(String(30), nullable=False, index=True)
    
    # Context relationships
    user_session_id = Column(Integer, ForeignKey("user_sessions.id", ondelete="SET NULL"), nullable=True)
    automation_session_id = Column(Integer, ForeignKey("automation_sessions.id", ondelete="SET NULL"), nullable=True)
    
    # Event details
    event_description = Column(String(500), nullable=False)
    event_details = Column(JSON, nullable=True)  # Additional structured data
    
    # Security and context
    ip_address = Column(String(45), nullable=True)
    user_agent = Column(String(500), nullable=True)
    request_id = Column(String(128), nullable=True, index=True)
    
    # Audit metadata
    timestamp = Column(DateTime(timezone=True), nullable=False, default=func.now(), index=True)
    severity_level = Column(String(20), nullable=False, default="INFO")
    
    # Performance tracking
    duration_ms = Column(Integer, nullable=True)  # Operation duration in milliseconds
    
    # Relationships
    user_session = relationship("UserSession", back_populates="audit_entries")
    session = relationship("AutomationSession", back_populates="audit_entries")
    
    # Constraints
    __table_args__ = (
        Index("idx_event_timestamp", "event_type", "timestamp"),
        Index("idx_category_severity", "event_category", "severity_level"),
        Index("idx_user_session_timestamp", "user_session_id", "timestamp"),
        CheckConstraint("duration_ms >= 0", name="check_duration_positive"),
        CheckConstraint("severity_level IN ('DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL')", 
                       name="check_severity_level"),
    )
    
    @validates('event_type')
    def validate_event_type(self, key, event_type):
        """Validate event type against allowed values."""
        if event_type not in [e.value for e in AuditEventType]:
            raise ValueError(f"Invalid event type: {event_type}")
        return event_type
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert model to dictionary representation."""
        return {
            "id": self.id,
            "event_type": self.event_type,
            "event_category": self.event_category,
            "user_session_id": self.user_session_id,
            "automation_session_id": self.automation_session_id,
            "event_description": self.event_description,
            "event_details": self.event_details,
            "ip_address": self.ip_address,
            "user_agent": self.user_agent,
            "request_id": self.request_id,
            "timestamp": self.timestamp.isoformat() if self.timestamp else None,
            "severity_level": self.severity_level,
            "duration_ms": self.duration_ms,
        }


# Helper function for model registration
def get_all_models() -> List:
    """Get list of all model classes for registration."""
    return [TransactionData, AutomationSession, UserSession, AuditEntry]