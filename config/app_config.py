"""
Application configuration management.
Provides environment-based configuration with validation and security.
"""

import os
import secrets
import base64
from typing import Dict, Any, Optional, List
from pathlib import Path


class BaseConfig:
    """Base configuration class with common settings."""
    
    # Flask settings
    SECRET_KEY = os.getenv('SECRET_KEY', secrets.token_urlsafe(32))
    
    # Database settings
    DATABASE_URL = os.getenv('DATABASE_URL', 'sqlite:///data/belgian_tax_automation.db')
    DATABASE_ENCRYPTION_KEY = os.getenv('DATABASE_ENCRYPTION_KEY', base64.b64encode(secrets.token_bytes(32)).decode())
    AUTO_MIGRATE = os.getenv('AUTO_MIGRATE', 'False').lower() == 'true'
    
    # Session settings
    SESSION_TIMEOUT = int(os.getenv('SESSION_TIMEOUT', '3600'))  # 1 hour
    SESSION_REFRESH_THRESHOLD = int(os.getenv('SESSION_REFRESH_THRESHOLD', '300'))  # 5 minutes
    MAX_CONCURRENT_SESSIONS = int(os.getenv('MAX_CONCURRENT_SESSIONS', '5'))
    SESSION_COOKIE_SECURE = os.getenv('SESSION_COOKIE_SECURE', 'True').lower() == 'true'
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = 'Strict'
    
    # Security settings
    CSRF_TOKEN_EXPIRES = int(os.getenv('CSRF_TOKEN_EXPIRES', '3600'))
    RATE_LIMIT_PER_MINUTE = int(os.getenv('RATE_LIMIT_PER_MINUTE', '60'))
    RATE_LIMIT_PER_HOUR = int(os.getenv('RATE_LIMIT_PER_HOUR', '1000'))
    MAX_CONTENT_LENGTH = int(os.getenv('MAX_CONTENT_LENGTH', str(10 * 1024 * 1024)))  # 10MB
    BLOCKED_USER_AGENTS = os.getenv('BLOCKED_USER_AGENTS', '').split(',') if os.getenv('BLOCKED_USER_AGENTS') else []
    
    # CORS settings
    CORS_ORIGINS = [
        'http://localhost:3000',
        'http://127.0.0.1:3000',
        'http://localhost:8000',
        'http://127.0.0.1:8000'
    ]
    
    # Logging settings
    LOG_LEVEL = os.getenv('LOG_LEVEL', 'INFO')
    LOG_DIR = os.getenv('LOG_DIR', 'logs')
    LOG_MAX_BYTES = int(os.getenv('LOG_MAX_BYTES', str(10 * 1024 * 1024)))  # 10MB
    LOG_BACKUP_COUNT = int(os.getenv('LOG_BACKUP_COUNT', '5'))
    JSON_LOGGING = os.getenv('JSON_LOGGING', 'False').lower() == 'true'
    
    # Browser automation settings
    BROWSER_TYPE = os.getenv('BROWSER_TYPE', 'chrome')
    BROWSER_HEADLESS = os.getenv('BROWSER_HEADLESS', 'True').lower() == 'true'
    BROWSER_TIMEOUT = int(os.getenv('BROWSER_TIMEOUT', '30000'))  # 30 seconds
    BROWSER_SCREENSHOT_DIR = os.getenv('BROWSER_SCREENSHOT_DIR', 'data/screenshots')
    
    # Form mapping settings
    FORM_MAPPINGS_DIR = os.getenv('FORM_MAPPINGS_DIR', 'config/form_mappings')
    DEFAULT_FORM_MAPPING = os.getenv('DEFAULT_FORM_MAPPING', 'stock_transaction_form.json')
    
    # Data retention settings
    DATA_RETENTION_DAYS = int(os.getenv('DATA_RETENTION_DAYS', '30'))
    AUTO_CLEANUP_ENABLED = os.getenv('AUTO_CLEANUP_ENABLED', 'True').lower() == 'true'
    
    # Flask server settings
    FLASK_HOST = os.getenv('FLASK_HOST', '127.0.0.1')
    FLASK_PORT = int(os.getenv('FLASK_PORT', '8000'))
    FLASK_DEBUG = os.getenv('FLASK_DEBUG', 'False').lower() == 'true'
    
    @classmethod
    def validate_config(cls) -> Dict[str, Any]:
        """
        Validate configuration values and return validation results.
        
        Returns:
            Dictionary with validation results and errors
        """
        errors = []
        warnings = []
        
        # Validate secret key
        if not cls.SECRET_KEY or len(cls.SECRET_KEY) < 32:
            errors.append("SECRET_KEY must be at least 32 characters long")
        
        # Validate database encryption key
        try:
            decoded_key = base64.b64decode(cls.DATABASE_ENCRYPTION_KEY)
            if len(decoded_key) != 32:
                errors.append("DATABASE_ENCRYPTION_KEY must be a base64-encoded 32-byte key")
        except Exception:
            errors.append("DATABASE_ENCRYPTION_KEY must be valid base64")
        
        # Validate session timeout
        if cls.SESSION_TIMEOUT < 300:  # 5 minutes minimum
            warnings.append("SESSION_TIMEOUT is less than 5 minutes, consider increasing for security")
        
        # Validate rate limits
        if cls.RATE_LIMIT_PER_MINUTE <= 0 or cls.RATE_LIMIT_PER_HOUR <= 0:
            errors.append("Rate limits must be positive integers")
        
        if cls.RATE_LIMIT_PER_MINUTE > cls.RATE_LIMIT_PER_HOUR:
            errors.append("Per-minute rate limit cannot exceed per-hour rate limit")
        
        # Validate directories
        directories_to_check = [
            ('LOG_DIR', cls.LOG_DIR),
            ('BROWSER_SCREENSHOT_DIR', cls.BROWSER_SCREENSHOT_DIR),
            ('FORM_MAPPINGS_DIR', cls.FORM_MAPPINGS_DIR)
        ]
        
        for name, directory in directories_to_check:
            path = Path(directory)
            if not path.exists():
                warnings.append(f"{name} directory does not exist: {directory}")
        
        # Validate browser type
        valid_browsers = ['chrome', 'firefox', 'edge']
        if cls.BROWSER_TYPE.lower() not in valid_browsers:
            errors.append(f"BROWSER_TYPE must be one of: {valid_browsers}")
        
        # Validate CORS origins
        for origin in cls.CORS_ORIGINS:
            if not (origin.startswith('http://localhost') or origin.startswith('http://127.0.0.1')):
                warnings.append(f"Non-localhost CORS origin detected: {origin}")
        
        return {
            'valid': len(errors) == 0,
            'errors': errors,
            'warnings': warnings
        }
    
    @classmethod
    def ensure_directories(cls) -> None:
        """Ensure required directories exist."""
        directories = [
            cls.LOG_DIR,
            cls.BROWSER_SCREENSHOT_DIR,
            cls.FORM_MAPPINGS_DIR,
            'data'  # Data directory
        ]
        
        for directory in directories:
            Path(directory).mkdir(parents=True, exist_ok=True)


class DevelopmentConfig(BaseConfig):
    """Development configuration."""
    
    ENV = 'development'
    DEBUG = True
    FLASK_DEBUG = True
    
    # Less strict security for development
    SESSION_COOKIE_SECURE = False  # Allow HTTP in development
    
    # More verbose logging
    LOG_LEVEL = 'DEBUG'
    
    # Browser visible for development
    BROWSER_HEADLESS = False


class TestingConfig(BaseConfig):
    """Testing configuration."""
    
    ENV = 'testing'
    TESTING = True
    DEBUG = True
    
    # Use in-memory database for testing
    DATABASE_URL = 'sqlite:///:memory:'
    
    # Disable auto-migration for tests
    AUTO_MIGRATE = False
    
    # Shorter timeouts for faster tests
    SESSION_TIMEOUT = 300  # 5 minutes
    BROWSER_TIMEOUT = 5000  # 5 seconds
    
    # Headless browser for CI
    BROWSER_HEADLESS = True
    
    # Disable data cleanup for tests
    AUTO_CLEANUP_ENABLED = False


class ProductionConfig(BaseConfig):
    """Production configuration."""
    
    ENV = 'production'
    DEBUG = False
    FLASK_DEBUG = False
    
    # Strict security for production
    SESSION_COOKIE_SECURE = True
    JSON_LOGGING = True
    
    # Conservative rate limits
    RATE_LIMIT_PER_MINUTE = 30
    RATE_LIMIT_PER_HOUR = 500
    
    # Headless browser for production
    BROWSER_HEADLESS = True
    
    # Shorter data retention
    DATA_RETENTION_DAYS = 7
    
    @classmethod
    def validate_config(cls) -> Dict[str, Any]:
        """Production-specific validation."""
        result = super().validate_config()
        
        # Additional production checks
        if not os.getenv('SECRET_KEY'):
            result['errors'].append("SECRET_KEY environment variable must be explicitly set in production")
        
        if not os.getenv('DATABASE_ENCRYPTION_KEY'):
            result['errors'].append("DATABASE_ENCRYPTION_KEY environment variable must be explicitly set in production")
        
        if cls.DEBUG:
            result['warnings'].append("DEBUG mode is enabled in production")
        
        result['valid'] = len(result['errors']) == 0
        return result


def get_config_class(config_name: Optional[str] = None) -> BaseConfig:
    """
    Get configuration class based on environment.
    
    Args:
        config_name: Configuration environment name
        
    Returns:
        Configuration class instance
    """
    config_name = config_name or os.getenv('FLASK_ENV', 'development')
    
    config_classes = {
        'development': DevelopmentConfig,
        'testing': TestingConfig,
        'production': ProductionConfig
    }
    
    return config_classes.get(config_name, DevelopmentConfig)


def load_config(config_name: Optional[str] = None) -> Dict[str, Any]:
    """
    Load and validate configuration.
    
    Args:
        config_name: Configuration environment name
        
    Returns:
        Configuration dictionary with metadata
    """
    config_class = get_config_class(config_name)
    
    # Validate configuration
    validation = config_class.validate_config()
    
    # Ensure directories exist
    config_class.ensure_directories()
    
    # Prepare configuration info
    config_info = {
        'environment': config_class.ENV if hasattr(config_class, 'ENV') else 'unknown',
        'debug': getattr(config_class, 'DEBUG', False),
        'validation': validation,
        'config_class': config_class.__name__
    }
    
    return config_info


def get_form_mapping_path(form_name: str) -> Path:
    """
    Get path to form mapping file.
    
    Args:
        form_name: Name of the form mapping file
        
    Returns:
        Path to form mapping file
    """
    config = get_config_class()
    mappings_dir = Path(config.FORM_MAPPINGS_DIR)
    
    if not form_name.endswith('.json'):
        form_name += '.json'
    
    return mappings_dir / form_name


def validate_environment() -> Dict[str, Any]:
    """
    Validate entire environment configuration.
    
    Returns:
        Comprehensive validation results
    """
    config_class = get_config_class()
    validation = config_class.validate_config()
    
    # Check for .env file
    env_file = Path('.env')
    validation['env_file_exists'] = env_file.exists()
    
    # Check database file directory
    db_url = config_class.DATABASE_URL
    if db_url.startswith('sqlite:///'):
        db_path = Path(db_url.replace('sqlite:///', ''))
        db_dir = db_path.parent
        validation['database_dir_exists'] = db_dir.exists()
        validation['database_dir_writable'] = os.access(db_dir, os.W_OK) if db_dir.exists() else False
    
    # Check form mappings
    form_mappings_dir = Path(config_class.FORM_MAPPINGS_DIR)
    validation['form_mappings_dir_exists'] = form_mappings_dir.exists()
    
    if form_mappings_dir.exists():
        default_mapping = form_mappings_dir / config_class.DEFAULT_FORM_MAPPING
        validation['default_form_mapping_exists'] = default_mapping.exists()
    
    return validation