"""
Comprehensive logging and monitoring system for Belgian Tax Form Browser Automation.

Provides audit trails, performance monitoring, security event tracking,
and constitutional compliance logging.
"""

import logging
import logging.handlers
import os
import json
import time
import threading
from typing import Dict, Any, Optional, List, Callable
from datetime import datetime, timezone
from pathlib import Path
from dataclasses import dataclass, asdict
from enum import Enum
import traceback
import hashlib
from functools import wraps

from ..config.settings import Config, LoggingConfig
from ..models import AuditEntry


class LogLevel(str, Enum):
    """Log level enumeration."""
    DEBUG = "DEBUG"
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"
    CRITICAL = "CRITICAL"


class AuditEventType(str, Enum):
    """Audit event type enumeration."""
    AUTHENTICATION = "AUTHENTICATION"
    SESSION_START = "SESSION_START"
    SESSION_END = "SESSION_END"
    FORM_ACCESS = "FORM_ACCESS"
    FORM_FILL = "FORM_FILL"
    FORM_VALIDATE = "FORM_VALIDATE"
    FORM_SUBMIT_ATTEMPT = "FORM_SUBMIT_ATTEMPT"
    DATA_ACCESS = "DATA_ACCESS"
    DATA_MODIFY = "DATA_MODIFY"
    SECURITY_EVENT = "SECURITY_EVENT"
    PERFORMANCE_EVENT = "PERFORMANCE_EVENT"
    ERROR_EVENT = "ERROR_EVENT"
    CONSTITUTIONAL_COMPLIANCE = "CONSTITUTIONAL_COMPLIANCE"


@dataclass
class LogEvent:
    """Structured log event data."""
    timestamp: str
    level: str
    logger_name: str
    message: str
    module: str
    function: str
    line_number: int
    thread_id: int
    request_id: Optional[str] = None
    session_id: Optional[str] = None
    user_id: Optional[str] = None
    duration_ms: Optional[float] = None
    extra_data: Optional[Dict[str, Any]] = None


@dataclass
class AuditEvent:
    """Audit event for constitutional compliance."""
    timestamp: str
    event_type: str
    event_category: str
    description: str
    user_session_id: Optional[str] = None
    automation_session_id: Optional[str] = None
    ip_address: Optional[str] = None
    user_agent: Optional[str] = None
    request_id: Optional[str] = None
    details: Optional[Dict[str, Any]] = None
    severity_level: str = "INFO"
    duration_ms: Optional[int] = None


class PerformanceMonitor:
    """Performance monitoring and metrics collection."""
    
    def __init__(self):
        """Initialize performance monitor."""
        self.metrics = {
            'request_count': 0,
            'request_duration_sum': 0.0,
            'request_duration_max': 0.0,
            'error_count': 0,
            'automation_session_count': 0,
            'form_fill_duration_sum': 0.0,
            'browser_operation_count': 0
        }
        self.lock = threading.Lock()
        self.request_history = []
        self.max_history_size = 1000
    
    def record_request(self, duration: float, status_code: int, endpoint: str) -> None:
        """Record API request metrics."""
        with self.lock:
            self.metrics['request_count'] += 1
            self.metrics['request_duration_sum'] += duration
            self.metrics['request_duration_max'] = max(self.metrics['request_duration_max'], duration)
            
            if status_code >= 400:
                self.metrics['error_count'] += 1
            
            # Maintain request history
            self.request_history.append({
                'timestamp': time.time(),
                'duration': duration,
                'status_code': status_code,
                'endpoint': endpoint
            })
            
            if len(self.request_history) > self.max_history_size:
                self.request_history.pop(0)
    
    def record_automation_event(self, event_type: str, duration: float) -> None:
        """Record automation event metrics."""
        with self.lock:
            if event_type == 'session_start':
                self.metrics['automation_session_count'] += 1
            elif event_type == 'form_fill':
                self.metrics['form_fill_duration_sum'] += duration
            elif event_type.startswith('browser_'):
                self.metrics['browser_operation_count'] += 1
    
    def get_metrics(self) -> Dict[str, Any]:
        """Get current performance metrics."""
        with self.lock:
            avg_request_duration = (
                self.metrics['request_duration_sum'] / self.metrics['request_count']
                if self.metrics['request_count'] > 0 else 0
            )
            
            avg_form_fill_duration = (
                self.metrics['form_fill_duration_sum'] / max(1, len([
                    h for h in self.request_history 
                    if h.get('endpoint', '').endswith('fill-form')
                ]))
            )
            
            return {
                **self.metrics.copy(),
                'avg_request_duration': avg_request_duration,
                'avg_form_fill_duration': avg_form_fill_duration,
                'recent_requests': len(self.request_history),
                'uptime_hours': (time.time() - getattr(self, 'start_time', time.time())) / 3600
            }
    
    def reset_metrics(self) -> None:
        """Reset all metrics."""
        with self.lock:
            for key in self.metrics:
                if isinstance(self.metrics[key], (int, float)):
                    self.metrics[key] = 0
            self.request_history.clear()


class AuditLogger:
    """Audit logging for constitutional compliance."""
    
    def __init__(self, config: LoggingConfig, db_session_factory: Callable = None):
        """Initialize audit logger."""
        self.config = config
        self.db_session_factory = db_session_factory
        self.audit_file_logger = None
        self.setup_audit_logging()
    
    def setup_audit_logging(self) -> None:
        """Setup audit file logging."""
        if self.config.enable_audit_logging:
            audit_log_path = Path(self.config.audit_log_path)
            audit_log_path.parent.mkdir(parents=True, exist_ok=True)
            
            # Create audit file handler
            self.audit_file_logger = logging.getLogger('audit')
            self.audit_file_logger.setLevel(logging.INFO)
            
            # Rotating file handler for audit logs
            file_handler = logging.handlers.RotatingFileHandler(
                audit_log_path,
                maxBytes=50 * 1024 * 1024,  # 50MB
                backupCount=10,
                encoding='utf-8'
            )
            
            # JSON formatter for structured audit logs
            class AuditFormatter(logging.Formatter):
                def format(self, record):
                    audit_data = {
                        'timestamp': datetime.fromtimestamp(record.created, tz=timezone.utc).isoformat(),
                        'level': record.levelname,
                        'event_type': getattr(record, 'event_type', 'UNKNOWN'),
                        'message': record.getMessage(),
                        'details': getattr(record, 'details', {}),
                        'session_id': getattr(record, 'session_id', None),
                        'request_id': getattr(record, 'request_id', None),
                        'ip_address': getattr(record, 'ip_address', None)
                    }
                    return json.dumps(audit_data)
            
            file_handler.setFormatter(AuditFormatter())
            self.audit_file_logger.addHandler(file_handler)
            self.audit_file_logger.propagate = False
    
    def log_audit_event(self, audit_event: AuditEvent) -> None:
        """Log audit event to file and database."""
        try:
            # Log to file
            if self.audit_file_logger:
                self.audit_file_logger.info(
                    audit_event.description,
                    extra={
                        'event_type': audit_event.event_type,
                        'details': audit_event.details or {},
                        'session_id': audit_event.user_session_id,
                        'request_id': audit_event.request_id,
                        'ip_address': audit_event.ip_address
                    }
                )
            
            # Log to database if available
            if self.db_session_factory:
                try:
                    with self.db_session_factory() as session:
                        db_audit = AuditEntry(
                            event_type=audit_event.event_type,
                            event_category=audit_event.event_category,
                            event_description=audit_event.description,
                            event_details=audit_event.details,
                            user_session_id=audit_event.user_session_id,
                            automation_session_id=audit_event.automation_session_id,
                            ip_address=audit_event.ip_address,
                            user_agent=audit_event.user_agent,
                            request_id=audit_event.request_id,
                            severity_level=audit_event.severity_level,
                            duration_ms=audit_event.duration_ms
                        )
                        session.add(db_audit)
                        session.commit()
                except Exception as db_error:
                    logging.getLogger(__name__).error(f"Failed to log audit event to database: {db_error}")
        
        except Exception as e:
            logging.getLogger(__name__).error(f"Failed to log audit event: {e}")


class SecurityLogger:
    """Security event logging and monitoring."""
    
    def __init__(self, audit_logger: AuditLogger):
        """Initialize security logger."""
        self.audit_logger = audit_logger
        self.security_events = []
        self.suspicious_activity_threshold = 10
        
    def log_security_event(self, event_type: str, description: str, 
                          severity: str = "WARNING", **kwargs) -> None:
        """Log security-related event."""
        audit_event = AuditEvent(
            timestamp=datetime.now(timezone.utc).isoformat(),
            event_type="SECURITY_EVENT",
            event_category="SECURITY",
            description=f"{event_type}: {description}",
            severity_level=severity,
            details=kwargs
        )
        
        self.audit_logger.log_audit_event(audit_event)
        
        # Track security events
        self.security_events.append({
            'timestamp': time.time(),
            'event_type': event_type,
            'severity': severity,
            'description': description
        })
        
        # Keep only recent events
        cutoff_time = time.time() - 3600  # 1 hour
        self.security_events = [
            event for event in self.security_events 
            if event['timestamp'] > cutoff_time
        ]
        
        # Check for suspicious activity
        if len(self.security_events) > self.suspicious_activity_threshold:
            self.log_security_event(
                "SUSPICIOUS_ACTIVITY",
                f"High security event rate: {len(self.security_events)} events in 1 hour",
                "CRITICAL"
            )
    
    def get_security_summary(self) -> Dict[str, Any]:
        """Get security event summary."""
        recent_events = [
            event for event in self.security_events 
            if event['timestamp'] > time.time() - 3600
        ]
        
        return {
            'recent_events_count': len(recent_events),
            'critical_events': len([e for e in recent_events if e['severity'] == 'CRITICAL']),
            'warning_events': len([e for e in recent_events if e['severity'] == 'WARNING']),
            'last_event_time': max([e['timestamp'] for e in recent_events]) if recent_events else None
        }


class ConstitutionalComplianceLogger:
    """Logger for constitutional compliance requirements."""
    
    def __init__(self, audit_logger: AuditLogger):
        """Initialize constitutional compliance logger."""
        self.audit_logger = audit_logger
    
    def log_localhost_verification(self, ip_address: str, allowed: bool) -> None:
        """Log localhost-only access verification."""
        audit_event = AuditEvent(
            timestamp=datetime.now(timezone.utc).isoformat(),
            event_type="CONSTITUTIONAL_COMPLIANCE",
            event_category="LOCALHOST_VERIFICATION",
            description=f"Localhost access verification: {ip_address} {'ALLOWED' if allowed else 'DENIED'}",
            ip_address=ip_address,
            severity_level="WARNING" if not allowed else "INFO",
            details={'ip_address': ip_address, 'access_allowed': allowed}
        )
        self.audit_logger.log_audit_event(audit_event)
    
    def log_submission_prevention(self, session_id: str, form_type: str) -> None:
        """Log automatic submission prevention (constitutional requirement)."""
        audit_event = AuditEvent(
            timestamp=datetime.now(timezone.utc).isoformat(),
            event_type="CONSTITUTIONAL_COMPLIANCE",
            event_category="SUBMISSION_PREVENTION",
            description=f"Automatic form submission prevented: {form_type}",
            automation_session_id=session_id,
            severity_level="INFO",
            details={'form_type': form_type, 'reason': 'Constitutional requirement: manual submission only'}
        )
        self.audit_logger.log_audit_event(audit_event)
    
    def log_data_encryption_status(self, data_type: str, encrypted: bool) -> None:
        """Log data encryption status."""
        audit_event = AuditEvent(
            timestamp=datetime.now(timezone.utc).isoformat(),
            event_type="CONSTITUTIONAL_COMPLIANCE",
            event_category="DATA_ENCRYPTION",
            description=f"Data encryption status: {data_type} {'ENCRYPTED' if encrypted else 'UNENCRYPTED'}",
            severity_level="ERROR" if not encrypted else "INFO",
            details={'data_type': data_type, 'encrypted': encrypted}
        )
        self.audit_logger.log_audit_event(audit_event)
    
    def log_audit_trail_status(self, operation: str, audit_recorded: bool) -> None:
        """Log audit trail recording status."""
        audit_event = AuditEvent(
            timestamp=datetime.now(timezone.utc).isoformat(),
            event_type="CONSTITUTIONAL_COMPLIANCE", 
            event_category="AUDIT_TRAIL",
            description=f"Audit trail: {operation} {'RECORDED' if audit_recorded else 'MISSING'}",
            severity_level="ERROR" if not audit_recorded else "INFO",
            details={'operation': operation, 'audit_recorded': audit_recorded}
        )
        self.audit_logger.log_audit_event(audit_event)


class BelgianTaxLogger:
    """Main logging system for Belgian Tax Form Browser Automation."""
    
    def __init__(self, config: Config):
        """Initialize the Belgian Tax logging system."""
        self.config = config
        self.logging_config = config.logging
        
        # Initialize components
        self.performance_monitor = PerformanceMonitor()
        self.performance_monitor.start_time = time.time()
        
        self.audit_logger = AuditLogger(self.logging_config)
        self.security_logger = SecurityLogger(self.audit_logger)
        self.compliance_logger = ConstitutionalComplianceLogger(self.audit_logger)
        
        # Setup main application logging
        self.setup_application_logging()
        
        self.logger = logging.getLogger(__name__)
        self.logger.info("Belgian Tax automation logging system initialized")
    
    def setup_application_logging(self) -> None:
        """Setup main application logging configuration."""
        # Create logs directory
        if self.logging_config.enable_file_logging:
            log_file_path = Path(self.logging_config.log_file_path)
            log_file_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Configure root logger
        root_logger = logging.getLogger()
        root_logger.setLevel(getattr(logging, self.logging_config.log_level))
        
        # Clear existing handlers
        for handler in root_logger.handlers[:]:
            root_logger.removeHandler(handler)
        
        # Create formatter
        formatter = logging.Formatter(
            self.logging_config.log_format,
            datefmt='%Y-%m-%d %H:%M:%S'
        )
        
        # Console handler
        if self.logging_config.enable_console_logging:
            console_handler = logging.StreamHandler()
            console_handler.setFormatter(formatter)
            root_logger.addHandler(console_handler)
        
        # File handler with rotation
        if self.logging_config.enable_file_logging:
            file_handler = logging.handlers.RotatingFileHandler(
                self.logging_config.log_file_path,
                maxBytes=self.logging_config.log_file_max_size,
                backupCount=self.logging_config.log_file_backup_count,
                encoding='utf-8'
            )
            file_handler.setFormatter(formatter)
            root_logger.addHandler(file_handler)
    
    def set_database_session_factory(self, db_session_factory: Callable) -> None:
        """Set database session factory for audit logging."""
        self.audit_logger.db_session_factory = db_session_factory
    
    def log_performance_event(self, operation: str, duration: float, **kwargs) -> None:
        """Log performance event."""
        if self.logging_config.enable_performance_logging:
            if duration > self.logging_config.slow_query_threshold:
                audit_event = AuditEvent(
                    timestamp=datetime.now(timezone.utc).isoformat(),
                    event_type="PERFORMANCE_EVENT",
                    event_category="SLOW_OPERATION",
                    description=f"Slow operation detected: {operation} took {duration:.3f}s",
                    severity_level="WARNING",
                    duration_ms=int(duration * 1000),
                    details={'operation': operation, 'duration_seconds': duration, **kwargs}
                )
                self.audit_logger.log_audit_event(audit_event)
    
    def get_system_status(self) -> Dict[str, Any]:
        """Get comprehensive system status."""
        return {
            'logging': {
                'file_logging_enabled': self.logging_config.enable_file_logging,
                'audit_logging_enabled': self.logging_config.enable_audit_logging,
                'performance_logging_enabled': self.logging_config.enable_performance_logging,
                'log_level': self.logging_config.log_level
            },
            'performance': self.performance_monitor.get_metrics(),
            'security': self.security_logger.get_security_summary(),
            'uptime': time.time() - self.performance_monitor.start_time
        }


# Decorators for automated logging
def log_performance(operation_name: str = None):
    """Decorator to automatically log function performance."""
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs):
            start_time = time.time()
            operation = operation_name or f"{func.__module__}.{func.__name__}"
            
            try:
                result = func(*args, **kwargs)
                duration = time.time() - start_time
                
                # Get logger instance if available
                if hasattr(args[0], 'logger') and hasattr(args[0].logger, 'log_performance_event'):
                    args[0].logger.log_performance_event(operation, duration)
                
                return result
            except Exception as e:
                duration = time.time() - start_time
                logging.getLogger(__name__).error(
                    f"Performance-logged function {operation} failed after {duration:.3f}s: {e}"
                )
                raise
        
        return wrapper
    return decorator


def log_audit_event(event_type: str, description: str = None):
    """Decorator to automatically log audit events."""
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs):
            event_desc = description or f"Function {func.__name__} executed"
            
            # Create audit event
            audit_event = AuditEvent(
                timestamp=datetime.now(timezone.utc).isoformat(),
                event_type=event_type,
                event_category="FUNCTION_CALL",
                description=event_desc,
                details={
                    'function': f"{func.__module__}.{func.__name__}",
                    'args_count': len(args),
                    'kwargs_keys': list(kwargs.keys())
                }
            )
            
            try:
                result = func(*args, **kwargs)
                
                # Log success
                if hasattr(args[0], 'logger') and hasattr(args[0].logger, 'audit_logger'):
                    args[0].logger.audit_logger.log_audit_event(audit_event)
                
                return result
            except Exception as e:
                # Log failure
                audit_event.severity_level = "ERROR"
                audit_event.description = f"{event_desc} - FAILED: {str(e)}"
                
                if hasattr(args[0], 'logger') and hasattr(args[0].logger, 'audit_logger'):
                    args[0].logger.audit_logger.log_audit_event(audit_event)
                
                raise
        
        return wrapper
    return decorator


# Currency Conversion and Stock Tax Extensions
class StockTaxLogger:
    """Extended logging for stock transaction tax operations."""
    
    def __init__(self, base_logger: BelgianTaxLogger):
        self.base_logger = base_logger
        self.audit_logger = base_logger.audit_logger
        self.logger = base_logger.main_logger
    
    def log_currency_conversion(self, from_currency: str, to_currency: str, exchange_rate: float, 
                              transaction_date, source: str, amount_original: float = None, 
                              amount_converted: float = None):
        """Log currency conversion events for audit trail."""
        event_data = {
            "from_currency": from_currency,
            "to_currency": to_currency,
            "exchange_rate": exchange_rate,
            "transaction_date": transaction_date.isoformat() if hasattr(transaction_date, 'isoformat') else str(transaction_date),
            "rate_source": source,
            "conversion_timestamp": datetime.now(timezone.utc).isoformat()
        }
        
        if amount_original is not None:
            event_data["amount_original"] = amount_original
        if amount_converted is not None:
            event_data["amount_converted"] = amount_converted
        
        audit_event = AuditEvent(
            timestamp=datetime.now(timezone.utc).isoformat(),
            event_type="CURRENCY_CONVERSION",
            event_category="STOCK_TAX",
            description=f"Currency conversion: {from_currency} to {to_currency} at rate {exchange_rate} from {source}",
            details=event_data
        )
        
        self.audit_logger.log_audit_event(audit_event)
    
    def log_tax_calculation(self, instrument_type: str, exchange_type: str, transaction_amount: float,
                          applicable_rate: float, calculated_tax: float, final_tax: float,
                          transaction_id: str = None):
        """Log tax calculation events for audit trail."""
        event_data = {
            "instrument_type": instrument_type,
            "exchange_type": exchange_type,
            "transaction_amount_eur": transaction_amount,
            "applicable_tax_rate": applicable_rate,
            "calculated_tax": calculated_tax,
            "final_tax_amount": final_tax,
            "calculation_timestamp": datetime.now(timezone.utc).isoformat()
        }
        
        if transaction_id:
            event_data["transaction_id"] = transaction_id
        
        audit_event = AuditEvent(
            timestamp=datetime.now(timezone.utc).isoformat(),
            event_type="TAX_CALCULATION",
            event_category="STOCK_TAX",
            description=f"Tax calculation: {instrument_type} on {exchange_type} exchange, amount {transaction_amount} EUR, tax {final_tax} EUR",
            details=event_data
        )
        
        self.audit_logger.log_audit_event(audit_event)
    
    def log_stock_transaction(self, transaction_data: dict):
        """Log stock transaction processing events."""
        event_data = {
            "transaction_id": transaction_data.get("transaction_id"),
            "instrument_type": transaction_data.get("instrument_type"),
            "instrument_name": transaction_data.get("instrument_name"),
            "exchange_name": transaction_data.get("exchange_name"),
            "transaction_date": transaction_data.get("transaction_date"),
            "original_currency": transaction_data.get("original_currency"),
            "processing_timestamp": datetime.now(timezone.utc).isoformat(),
            "data_minimization_applied": True
        }
        
        audit_event = AuditEvent(
            timestamp=datetime.now(timezone.utc).isoformat(),
            event_type="STOCK_TRANSACTION_PROCESSING",
            event_category="STOCK_TAX", 
            description=f"Stock transaction processed: {transaction_data.get('instrument_name')} on {transaction_data.get('exchange_name')}",
            details=event_data
        )
        
        self.audit_logger.log_audit_event(audit_event)
    
    def validate_stock_transaction_compliance(self, transaction_data: dict) -> bool:
        """Validate stock transaction data meets constitutional requirements."""
        compliance_checks = {
            "data_minimization": self._check_data_minimization(transaction_data),
            "currency_conversion_transparency": self._check_currency_transparency(transaction_data),
            "tax_calculation_accuracy": self._check_tax_calculation(transaction_data),
            "retention_policy": self._check_retention_compliance(transaction_data)
        }
        
        all_compliant = all(compliance_checks.values())
        
        audit_event = AuditEvent(
            timestamp=datetime.now(timezone.utc).isoformat(),
            event_type="CONSTITUTIONAL_COMPLIANCE_CHECK",
            event_category="COMPLIANCE",
            description=f"Stock transaction compliance check: {'PASS' if all_compliant else 'FAIL'}",
            severity_level="INFO" if all_compliant else "WARNING",
            details={
                "transaction_id": transaction_data.get("transaction_id"),
                "compliance_checks": compliance_checks,
                "overall_result": "COMPLIANT" if all_compliant else "NON_COMPLIANT"
            }
        )
        
        self.audit_logger.log_audit_event(audit_event)
        return all_compliant
    
    def _check_currency_transparency(self, transaction_data: dict) -> bool:
        """Check currency conversion transparency requirements."""
        required_fields = [
            "original_currency", "exchange_rate", "exchange_rate_source", 
            "total_amount_original", "total_amount_eur"
        ]
        
        # Skip check if transaction is already in EUR
        if transaction_data.get("original_currency") == "EUR":
            return True
        
        return all(
            field in transaction_data and transaction_data[field] is not None 
            for field in required_fields
        )
    
    def _check_tax_calculation(self, transaction_data: dict) -> bool:
        """Check tax calculation transparency and accuracy."""
        required_fields = [
            "applicable_tax_rate", "tax_base_amount", "calculated_tax", 
            "final_tax_amount", "instrument_type", "exchange_type"
        ]
        
        return all(
            field in transaction_data and transaction_data[field] is not None 
            for field in required_fields
        )
    
    def _check_data_minimization(self, transaction_data: dict) -> bool:
        """Check if data minimization principles are applied."""
        # Check that only necessary fields are included
        allowed_fields = {
            "transaction_id", "instrument_type", "instrument_name", "isin_code",
            "exchange_name", "exchange_type", "quantity", "unit_price",
            "total_amount_original", "original_currency", "exchange_rate",
            "total_amount_eur", "applicable_tax_rate", "calculated_tax",
            "final_tax_amount", "transaction_date", "tax_month", "tax_year"
        }
        
        return all(field in allowed_fields for field in transaction_data.keys())
    
    def _check_retention_compliance(self, transaction_data: dict) -> bool:
        """Check retention policy compliance."""
        # For Belgian tax purposes, transaction data should be retained for 7 years
        # This is a placeholder check - actual implementation would check against retention policies
        return True


# Factory function
def setup_logger(app) -> BelgianTaxLogger:
    """Setup logging system for Flask application."""
    config = app.config
    logger_instance = BelgianTaxLogger(config)
    
    # Store logger in app context
    app.belgian_tax_logger = logger_instance
    
    # Add stock tax logging extension
    app.stock_tax_logger = StockTaxLogger(logger_instance)
    
    # Set database session factory if available
    if hasattr(app, 'db_manager'):
        logger_instance.set_database_session_factory(app.db_manager.get_session)
    
    return logger_instance