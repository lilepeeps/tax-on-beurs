"""
Configuration management for Belgian Tax Form Browser Automation.

Provides environment-based configuration, Belgian tax authority settings,
form mappings loading, and validation rules management.
"""

import os
import json
import logging
from pathlib import Path
from typing import Dict, Any, List, Optional, Union
from dataclasses import dataclass, field
from urllib.parse import urlparse

logger = logging.getLogger(__name__)


@dataclass
class BelgianTaxConfig:
    """Configuration for Belgian tax authority settings."""
    
    # Tax authority URLs and endpoints
    tax_authority_base_url: str = "https://financien.belgium.be"
    login_url: str = "https://financien.belgium.be/nl/myminfi-aanmelden"
    forms_portal_url: str = "https://financien.belgium.be/nl/e-services"
    
    # Form-specific URLs (will be populated from form mappings)
    income_tax_url: str = ""
    vat_return_url: str = ""
    corporate_tax_url: str = ""
    stock_transaction_tax_url: str = "https://financien.belgium.be/nl/particulier/belastingen/inkomstenbelastingen/beurstaks"
    
    # Validation settings
    max_form_fields: int = 500
    max_field_length: int = 10000
    required_fields_validation: bool = True
    data_format_validation: bool = True
    
    # Browser automation settings
    page_load_timeout: int = 30
    element_wait_timeout: int = 10
    form_submission_delay: int = 5
    
    # Security settings
    enable_ssl_verification: bool = True
    allowed_domains: List[str] = field(default_factory=lambda: [
        "financien.belgium.be",
        "myminfi.belgium.be",
        "eservices.belgium.be"
    ])
    
    # Tax year settings
    current_tax_year: int = 2024
    supported_tax_years: List[int] = field(default_factory=lambda: [2020, 2021, 2022, 2023, 2024])


@dataclass
class CurrencyConfig:
    """Currency conversion configuration for stock transactions."""
    base_currency: str = "EUR"
    
    # Exchange rate APIs
    ecb_api_url: str = "https://www.ecb.europa.eu/stats/eurofxref/eurofxref-daily.xml"
    fallback_api_url: str = "https://api.exchangerate-api.com/v4/latest/EUR"
    bank_of_belgium_url: str = "https://www.nbb.be/en/statistics/exchange-rates"
    
    # Supported currencies for stock transactions
    supported_currencies: List[str] = field(default_factory=lambda: [
        "EUR", "USD", "GBP", "JPY", "CHF", "CAD", "AUD"
    ])
    
    # API settings
    rate_cache_timeout: int = 3600  # 1 hour
    api_timeout: int = 10
    max_retries: int = 3
    
    # Conversion settings
    decimal_places: int = 4
    rounding_mode: str = "ROUND_HALF_UP"
    

@dataclass
class StockTaxConfig:
    """Belgian stock transaction tax specific configuration."""
    
    # Tax rates by instrument type (percentages)
    belgian_stock_rate: float = 0.0035  # 0.35%
    foreign_stock_rate: float = 0.0035  # 0.35% 
    belgian_etf_rate: float = 0.0012   # 0.12%
    foreign_etf_rate: float = 0.0012   # 0.12%
    bond_rate: float = 0.0009          # 0.09%
    
    # Maximum tax amounts (EUR)
    stock_max_tax: float = 1600.00
    etf_max_tax: float = 4000.00
    bond_max_tax: float = 1300.00
    
    # Exchange classifications
    belgian_exchanges: List[str] = field(default_factory=lambda: [
        "Euronext Brussels", "XBRU", "Brussels Stock Exchange"
    ])
    us_exchanges: List[str] = field(default_factory=lambda: [
        "NYSE", "NASDAQ", "XNAS", "XNYS", "New York Stock Exchange", "NASDAQ Global Select Market"
    ])
    european_exchanges: List[str] = field(default_factory=lambda: [
        "Euronext Paris", "Euronext Amsterdam", "XPAR", "XAMS", "LSE", "XLON"
    ])
    other_exchanges: List[str] = field(default_factory=lambda: [
        "TSE", "XTKS", "Tokyo Stock Exchange", "SIX Swiss Exchange", "XSWX"
    ])
    
    # Instrument classification
    stock_keywords: List[str] = field(default_factory=lambda: [
        "stock", "share", "equity", "ordinary share", "common stock"
    ])
    etf_keywords: List[str] = field(default_factory=lambda: [
        "etf", "exchange traded fund", "index fund", "tracker"
    ])
    bond_keywords: List[str] = field(default_factory=lambda: [
        "bond", "obligation", "government bond", "corporate bond", "treasury"
    ])
    
    # Validation settings
    min_transaction_amount: float = 0.01
    max_transaction_amount: float = 10000000.00  # 10M EUR
    isin_pattern: str = r"^[A-Z]{2}[A-Z0-9]{9}[0-9]$"
    
    # Declaration settings
    declaration_months: List[str] = field(default_factory=lambda: [
        "01", "02", "03", "04", "05", "06", "07", "08", "09", "10", "11", "12"
    ])
    max_lookback_months: int = 12


@dataclass
class DatabaseConfig:
    """Database configuration settings."""
    
    database_url: str = "sqlite:///data/belgian_tax_automation.db"
    encryption_key: Optional[str] = None
    
    # Connection settings
    pool_size: int = 5
    pool_timeout: int = 30
    pool_recycle: int = 3600
    
    # Performance settings
    enable_echo: bool = False
    enable_query_cache: bool = True
    
    # Backup and maintenance
    enable_backups: bool = True
    backup_retention_days: int = 30
    auto_vacuum: bool = True


@dataclass
class SecurityConfig:
    """Security and middleware configuration."""
    
    # Rate limiting
    rate_limit_per_minute: int = 60
    rate_limit_per_hour: int = 1000
    
    # Request validation
    max_content_length: int = 10 * 1024 * 1024  # 10MB
    blocked_user_agents: List[str] = field(default_factory=list)
    
    # Session management
    session_timeout: int = 3600  # 1 hour
    session_cleanup_interval: int = 300  # 5 minutes
    
    # Encryption
    secret_key: Optional[str] = None
    enable_csrf_protection: bool = True
    
    # Audit logging
    log_all_requests: bool = True
    log_sensitive_data: bool = False
    audit_retention_days: int = 90


@dataclass
class LoggingConfig:
    """Logging configuration settings."""
    
    log_level: str = "INFO"
    log_format: str = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    
    # File logging
    enable_file_logging: bool = True
    log_file_path: str = "logs/belgian_tax_automation.log"
    log_file_max_size: int = 10 * 1024 * 1024  # 10MB
    log_file_backup_count: int = 5
    
    # Console logging
    enable_console_logging: bool = True
    
    # Audit logging
    enable_audit_logging: bool = True
    audit_log_path: str = "logs/audit.log"
    
    # Performance logging
    enable_performance_logging: bool = True
    slow_query_threshold: float = 1.0  # seconds


class Config:
    """Base configuration class with common settings."""
    
    def __init__(self, env: str = None):
        """Initialize configuration for specified environment."""
        self.env = env or os.getenv('FLASK_ENV', 'development')
        self.load_environment_variables()
        self.setup_configurations()
        self.validate_configuration()
    
    def load_environment_variables(self) -> None:
        """Load configuration from environment variables."""
        # Flask settings
        self.SECRET_KEY = os.getenv('SECRET_KEY')
        self.DEBUG = os.getenv('DEBUG', 'False').lower() in ['true', '1', 'yes']
        self.TESTING = False
        
        # Server settings
        self.HOST = os.getenv('HOST', '127.0.0.1')
        self.PORT = int(os.getenv('PORT', 8000))
        
        # Database settings
        self.DATABASE_URL = os.getenv('DATABASE_URL', 'sqlite:///data/belgian_tax_automation.db')
        self.DATABASE_ENCRYPTION_KEY = os.getenv('DATABASE_ENCRYPTION_KEY')
        
        # Security settings
        self.RATE_LIMIT_PER_MINUTE = int(os.getenv('RATE_LIMIT_PER_MINUTE', 60))
        self.RATE_LIMIT_PER_HOUR = int(os.getenv('RATE_LIMIT_PER_HOUR', 1000))
        self.MAX_CONTENT_LENGTH = int(os.getenv('MAX_CONTENT_LENGTH', 10 * 1024 * 1024))
        
        # Logging settings
        self.LOG_LEVEL = os.getenv('LOG_LEVEL', 'INFO')
        self.LOG_FILE_PATH = os.getenv('LOG_FILE_PATH', 'logs/belgian_tax_automation.log')
        
        # Belgian tax settings
        self.BELGIAN_TAX_BASE_URL = os.getenv('BELGIAN_TAX_BASE_URL', 'https://financien.belgium.be')
        self.CURRENT_TAX_YEAR = int(os.getenv('CURRENT_TAX_YEAR', 2024))
        
        # Browser automation settings
        self.BROWSER_HEADLESS = os.getenv('BROWSER_HEADLESS', 'True').lower() in ['true', '1', 'yes']
        self.BROWSER_TIMEOUT = int(os.getenv('BROWSER_TIMEOUT', 30))
        
        # Feature flags
        self.ENABLE_FORM_VALIDATION = os.getenv('ENABLE_FORM_VALIDATION', 'True').lower() in ['true', '1', 'yes']
        self.ENABLE_AUDIT_LOGGING = os.getenv('ENABLE_AUDIT_LOGGING', 'True').lower() in ['true', '1', 'yes']
        self.ENABLE_PERFORMANCE_MONITORING = os.getenv('ENABLE_PERFORMANCE_MONITORING', 'True').lower() in ['true', '1', 'yes']
    
    def setup_configurations(self) -> None:
        """Setup structured configuration objects."""
        self.belgian_tax = BelgianTaxConfig(
            tax_authority_base_url=self.BELGIAN_TAX_BASE_URL,
            current_tax_year=self.CURRENT_TAX_YEAR,
            page_load_timeout=self.BROWSER_TIMEOUT
        )
        
        self.currency = CurrencyConfig()
        
        self.stock_tax = StockTaxConfig()
        
        self.database = DatabaseConfig(
            database_url=self.DATABASE_URL,
            encryption_key=self.DATABASE_ENCRYPTION_KEY,
            enable_echo=self.DEBUG
        )
        
        self.security = SecurityConfig(
            rate_limit_per_minute=self.RATE_LIMIT_PER_MINUTE,
            rate_limit_per_hour=self.RATE_LIMIT_PER_HOUR,
            secret_key=self.SECRET_KEY,
            log_all_requests=self.ENABLE_AUDIT_LOGGING
        )
        
        self.logging = LoggingConfig(
            log_level=self.LOG_LEVEL,
            log_file_path=self.LOG_FILE_PATH,
            enable_file_logging=not self.TESTING,
            enable_audit_logging=self.ENABLE_AUDIT_LOGGING,
            enable_performance_logging=self.ENABLE_PERFORMANCE_MONITORING
        )
    
    def validate_configuration(self) -> None:
        """Validate configuration settings."""
        errors = []
        
        # Validate required settings
        if not self.SECRET_KEY:
            errors.append("SECRET_KEY is required")
        
        if not self.DATABASE_ENCRYPTION_KEY:
            logger.warning("DATABASE_ENCRYPTION_KEY not set - database encryption disabled")
        
        # Validate database URL
        if not self.validate_database_url(self.DATABASE_URL):
            errors.append(f"Invalid database URL: {self.DATABASE_URL}")
        
        # Validate host/port for localhost restriction
        if self.HOST not in ['127.0.0.1', 'localhost'] and self.env == 'production':
            errors.append(f"Host {self.HOST} violates localhost-only constitutional requirement")
        
        # Validate rate limits
        if self.RATE_LIMIT_PER_MINUTE <= 0 or self.RATE_LIMIT_PER_HOUR <= 0:
            errors.append("Rate limits must be positive integers")
        
        # Validate tax year
        if self.CURRENT_TAX_YEAR < 2020 or self.CURRENT_TAX_YEAR > 2030:
            errors.append(f"Invalid current tax year: {self.CURRENT_TAX_YEAR}")
        
        if errors:
            raise ValueError(f"Configuration validation failed: {'; '.join(errors)}")
    
    def validate_database_url(self, url: str) -> bool:
        """Validate database URL format."""
        try:
            parsed = urlparse(url)
            return parsed.scheme in ['sqlite', 'postgresql', 'mysql']
        except Exception:
            return False
    
    def load_form_mappings(self, mappings_dir: str = "config/form_mappings") -> Dict[str, Any]:
        """Load Belgian tax form mappings from configuration files."""
        mappings = {}
        mappings_path = Path(mappings_dir)
        
        if not mappings_path.exists():
            logger.warning(f"Form mappings directory not found: {mappings_dir}")
            return mappings
        
        try:
            for mapping_file in mappings_path.glob("*.json"):
                with open(mapping_file, 'r', encoding='utf-8') as f:
                    mapping_data = json.load(f)
                    form_name = mapping_file.stem
                    mappings[form_name] = mapping_data
                    logger.info(f"Loaded form mapping: {form_name}")
            
            logger.info(f"Loaded {len(mappings)} form mappings")
            return mappings
            
        except Exception as e:
            logger.error(f"Failed to load form mappings: {e}")
            return {}
    
    def get_form_validation_rules(self, form_type: str) -> Dict[str, Any]:
        """Get validation rules for specific form type."""
        validation_rules = {
            "income_tax": {
                "required_fields": ["tax_year", "taxpayer_id", "income_amount"],
                "field_formats": {
                    "taxpayer_id": r"^\d{11}$",  # Belgian national number
                    "income_amount": r"^\d+(\.\d{2})?$",
                    "tax_year": r"^(2020|2021|2022|2023|2024)$"
                },
                "max_amounts": {
                    "income_amount": 1000000  # 1M euros
                }
            },
            "vat_return": {
                "required_fields": ["period", "vat_number", "total_vat"],
                "field_formats": {
                    "vat_number": r"^BE\d{10}$",  # Belgian VAT number
                    "total_vat": r"^\d+(\.\d{2})?$",
                    "period": r"^\d{4}-(Q[1-4]|M(0[1-9]|1[0-2]))$"
                },
                "max_amounts": {
                    "total_vat": 100000  # 100K euros
                }
            },
            "stock_transaction_tax": {
                "required_fields": ["transaction_date", "instrument_type", "instrument_name", "exchange", "quantity", "unit_price", "original_currency", "total_amount_eur"],
                "field_formats": {
                    "isin_code": r"^[A-Z]{2}[A-Z0-9]{9}[0-9]$",
                    "quantity": r"^\d+(\.\d+)?$",
                    "unit_price": r"^\d+(\.\d+)?$",
                    "exchange_rate": r"^\d+(\.\d+)?$",
                    "total_amount_eur": r"^\d+(\.\d{2})?$",
                    "transaction_date": r"^\d{4}-\d{2}-\d{2}$"
                },
                "max_amounts": {
                    "total_amount_eur": 10000000,  # 10M euros
                    "calculated_tax": 4000  # Max tax amount for ETFs
                },
                "allowed_values": {
                    "instrument_type": ["stock", "etf", "bond", "warrant", "option"],
                    "original_currency": ["EUR", "USD", "GBP", "JPY", "CHF", "CAD", "AUD"]
                }
            }
        }
        
        return validation_rules.get(form_type, {})
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert configuration to dictionary."""
        return {
            "env": self.env,
            "secret_key_set": bool(self.SECRET_KEY),
            "database_url": self.DATABASE_URL,
            "host": self.HOST,
            "port": self.PORT,
            "debug": self.DEBUG,
            "belgian_tax": {
                "base_url": self.belgian_tax.tax_authority_base_url,
                "current_tax_year": self.belgian_tax.current_tax_year,
                "supported_years": self.belgian_tax.supported_tax_years
            },
            "security": {
                "rate_limit_minute": self.security.rate_limit_per_minute,
                "rate_limit_hour": self.security.rate_limit_per_hour,
                "max_content_length": self.security.max_content_length
            },
            "logging": {
                "level": self.logging.log_level,
                "file_logging": self.logging.enable_file_logging,
                "audit_logging": self.logging.enable_audit_logging
            }
        }


class DevelopmentConfig(Config):
    """Development environment configuration."""
    
    def __init__(self):
        super().__init__('development')
        self.DEBUG = True
        self.TESTING = False
        
        # Development-specific settings
        self.logging.log_level = "DEBUG"
        self.logging.enable_console_logging = True
        self.database.enable_echo = True
        self.security.log_sensitive_data = True  # For debugging only
        self.belgian_tax.page_load_timeout = 60  # Longer for debugging


class ProductionConfig(Config):
    """Production environment configuration."""
    
    def __init__(self):
        super().__init__('production')
        self.DEBUG = False
        self.TESTING = False
        
        # Production-specific settings
        self.logging.log_level = "WARNING"
        self.logging.enable_console_logging = False
        self.database.enable_echo = False
        self.security.log_sensitive_data = False
        
        # Enhanced security for production
        self.security.rate_limit_per_minute = 30
        self.security.session_timeout = 1800  # 30 minutes
        self.security.enable_csrf_protection = True


class TestingConfig(Config):
    """Testing environment configuration."""
    
    def __init__(self):
        super().__init__('testing')
        self.DEBUG = False
        self.TESTING = True
        
        # Testing-specific settings
        self.DATABASE_URL = "sqlite:///:memory:"  # In-memory database
        self.logging.enable_file_logging = False
        self.logging.enable_console_logging = False
        self.security.rate_limit_per_minute = 1000  # High for testing
        self.belgian_tax.page_load_timeout = 5  # Fast for tests


# Configuration factory
config_classes = {
    'development': DevelopmentConfig,
    'production': ProductionConfig,
    'testing': TestingConfig
}


def get_config(config_name: str = None) -> Config:
    """
    Get configuration instance for specified environment.
    
    Args:
        config_name: Environment name (development, production, testing)
        
    Returns:
        Configuration instance
    """
    if not config_name:
        config_name = os.getenv('FLASK_ENV', 'development')
    
    config_class = config_classes.get(config_name, DevelopmentConfig)
    return config_class()


def validate_belgian_national_number(national_number: str) -> bool:
    """
    Validate Belgian national number format.
    
    Args:
        national_number: 11-digit Belgian national number
        
    Returns:
        True if valid format
    """
    if not national_number or len(national_number) != 11:
        return False
    
    if not national_number.isdigit():
        return False
    
    # Check modulo 97 validation
    try:
        birth_date = national_number[:6]
        sequence = national_number[6:9]
        check_digits = int(national_number[9:11])
        
        # Calculate check digits
        base_number = int(birth_date + sequence)
        calculated_check = 97 - (base_number % 97)
        
        return calculated_check == check_digits
        
    except (ValueError, IndexError):
        return False


def validate_belgian_vat_number(vat_number: str) -> bool:
    """
    Validate Belgian VAT number format.
    
    Args:
        vat_number: Belgian VAT number (BE followed by 10 digits)
        
    Returns:
        True if valid format
    """
    if not vat_number or len(vat_number) != 12:
        return False
    
    if not vat_number.startswith('BE'):
        return False
    
    digits = vat_number[2:]
    if not digits.isdigit():
        return False
    
    # Check modulo 97 validation
    try:
        base_number = int(digits[:8])
        check_digits = int(digits[8:10])
        
        calculated_check = 97 - (base_number % 97)
        return calculated_check == check_digits
        
    except ValueError:
        return False