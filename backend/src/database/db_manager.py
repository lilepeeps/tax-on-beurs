"""
Database manager for Belgian Tax Form Browser Automation.

Provides encrypted SQLite database management with session handling,
migrations, and secure data storage for transaction data and automation sessions.
"""

import os
import sqlite3
from pathlib import Path
from typing import Optional, Dict, Any, List
import logging
from cryptography.fernet import Fernet
from sqlalchemy import create_engine, MetaData, text
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.pool import StaticPool
import base64
import hashlib

logger = logging.getLogger(__name__)


class DatabaseManager:
    """Manages encrypted SQLite database connections and operations."""
    
    def __init__(self, database_url: str, encryption_key: Optional[str] = None):
        """
        Initialize database manager with encryption.
        
        Args:
            database_url: SQLite database file path
            encryption_key: Base64 encoded encryption key (32 bytes)
        """
        self.database_url = database_url
        self._engine = None
        self._session_factory = None
        self._encryption_key = encryption_key
        self._cipher_suite = None
        
        if encryption_key:
            self._setup_encryption(encryption_key)
        
        self._setup_database()
    
    def _setup_encryption(self, encryption_key: str) -> None:
        """Setup Fernet encryption for sensitive data fields."""
        try:
            # Validate and setup encryption key
            key_bytes = base64.urlsafe_b64decode(encryption_key.encode())
            if len(key_bytes) != 32:
                raise ValueError("Encryption key must be 32 bytes when base64 decoded")
            
            self._cipher_suite = Fernet(encryption_key.encode())
            logger.info("Database encryption initialized successfully")
            
        except Exception as e:
            logger.error(f"Failed to setup database encryption: {e}")
            raise ValueError(f"Invalid encryption key: {e}")
    
    def _setup_database(self) -> None:
        """Initialize SQLite database engine and session factory."""
        try:
            # Ensure database directory exists
            db_path = Path(self.database_url.replace('sqlite:///', ''))
            db_path.parent.mkdir(parents=True, exist_ok=True)
            
            # Create SQLite engine with optimizations
            self._engine = create_engine(
                self.database_url,
                poolclass=StaticPool,
                connect_args={
                    "check_same_thread": False,
                    "timeout": 30,
                    "isolation_level": None,  # Autocommit mode
                },
                echo=False  # Set to True for SQL debugging
            )
            
            # Configure SQLite for better performance and security
            with self._engine.connect() as conn:
                conn.execute(text("PRAGMA foreign_keys=ON"))
                conn.execute(text("PRAGMA journal_mode=WAL"))
                conn.execute(text("PRAGMA synchronous=NORMAL"))
                conn.execute(text("PRAGMA temp_store=MEMORY"))
                conn.execute(text("PRAGMA mmap_size=268435456"))  # 256MB
                conn.commit()
            
            self._session_factory = sessionmaker(bind=self._engine)
            logger.info(f"Database initialized: {self.database_url}")
            
        except Exception as e:
            logger.error(f"Failed to initialize database: {e}")
            raise
    
    def get_session(self) -> Session:
        """Get a new database session."""
        if not self._session_factory:
            raise RuntimeError("Database not initialized")
        return self._session_factory()
    
    def encrypt_data(self, data: str) -> str:
        """
        Encrypt sensitive data for storage.
        
        Args:
            data: Plain text data to encrypt
            
        Returns:
            Base64 encoded encrypted data
            
        Raises:
            RuntimeError: If encryption not configured
        """
        if not self._cipher_suite:
            raise RuntimeError("Database encryption not configured")
        
        try:
            encrypted_bytes = self._cipher_suite.encrypt(data.encode('utf-8'))
            return base64.b64encode(encrypted_bytes).decode('ascii')
        except Exception as e:
            logger.error(f"Failed to encrypt data: {e}")
            raise
    
    def decrypt_data(self, encrypted_data: str) -> str:
        """
        Decrypt stored data.
        
        Args:
            encrypted_data: Base64 encoded encrypted data
            
        Returns:
            Decrypted plain text data
            
        Raises:
            RuntimeError: If encryption not configured
        """
        if not self._cipher_suite:
            raise RuntimeError("Database encryption not configured")
        
        try:
            encrypted_bytes = base64.b64decode(encrypted_data.encode('ascii'))
            decrypted_bytes = self._cipher_suite.decrypt(encrypted_bytes)
            return decrypted_bytes.decode('utf-8')
        except Exception as e:
            logger.error(f"Failed to decrypt data: {e}")
            raise
    
    def create_tables(self, metadata: MetaData) -> None:
        """Create database tables from SQLAlchemy metadata."""
        try:
            metadata.create_all(self._engine)
            logger.info("Database tables created successfully")
        except Exception as e:
            logger.error(f"Failed to create tables: {e}")
            raise
    
    def execute_migration(self, migration_sql: str) -> None:
        """Execute database migration SQL."""
        try:
            with self._engine.connect() as conn:
                conn.execute(text(migration_sql))
                conn.commit()
            logger.info("Migration executed successfully")
        except Exception as e:
            logger.error(f"Failed to execute migration: {e}")
            raise
    
    def health_check(self) -> Dict[str, Any]:
        """
        Perform database health check.
        
        Returns:
            Dictionary with health status and metrics
        """
        try:
            with self._engine.connect() as conn:
                # Test basic connectivity
                result = conn.execute(text("SELECT 1")).fetchone()
                if result[0] != 1:
                    raise RuntimeError("Database query test failed")
                
                # Get database size
                db_size = conn.execute(text(
                    "SELECT page_count * page_size as size FROM pragma_page_count(), pragma_page_size()"
                )).fetchone()[0]
                
                # Test encryption if configured
                encryption_status = "enabled" if self._cipher_suite else "disabled"
                
                return {
                    "status": "healthy",
                    "database_size_bytes": db_size,
                    "encryption_status": encryption_status,
                    "connection_pool_size": self._engine.pool.size(),
                }
        except Exception as e:
            logger.error(f"Database health check failed: {e}")
            return {
                "status": "unhealthy",
                "error": str(e),
                "encryption_status": "unknown",
            }
    
    def cleanup_expired_data(self, retention_days: int = 30) -> int:
        """
        Clean up expired data based on retention policy.
        
        Args:
            retention_days: Number of days to retain data
            
        Returns:
            Number of records cleaned up
        """
        try:
            cutoff_date = "datetime('now', '-{} days')".format(retention_days)
            
            with self._engine.connect() as conn:
                # Clean up expired sessions
                result = conn.execute(text(f"""
                    DELETE FROM automation_sessions 
                    WHERE created_at < {cutoff_date}
                    AND status IN ('COMPLETED', 'FAILED', 'CANCELLED')
                """))
                
                sessions_deleted = result.rowcount
                
                # Clean up orphaned transaction data
                result = conn.execute(text(f"""
                    DELETE FROM transaction_data 
                    WHERE created_at < {cutoff_date}
                    AND session_id NOT IN (SELECT id FROM automation_sessions)
                """))
                
                transactions_deleted = result.rowcount
                
                # Clean up old audit entries
                result = conn.execute(text(f"""
                    DELETE FROM audit_entries 
                    WHERE timestamp < {cutoff_date}
                """))
                
                audit_deleted = result.rowcount
                
                conn.commit()
                
                total_deleted = sessions_deleted + transactions_deleted + audit_deleted
                logger.info(f"Cleaned up {total_deleted} expired records")
                
                return total_deleted
                
        except Exception as e:
            logger.error(f"Failed to cleanup expired data: {e}")
            return 0
    
    def close(self) -> None:
        """Close database connections and cleanup resources."""
        try:
            if self._engine:
                self._engine.dispose()
            logger.info("Database connections closed")
        except Exception as e:
            logger.error(f"Error closing database: {e}")


def generate_encryption_key() -> str:
    """
    Generate a new Fernet encryption key.
    
    Returns:
        Base64 encoded 32-byte encryption key
    """
    return base64.urlsafe_b64encode(Fernet.generate_key()).decode('ascii')


def create_database_manager(
    database_url: str, 
    encryption_key: Optional[str] = None
) -> DatabaseManager:
    """
    Factory function to create configured database manager.
    
    Args:
        database_url: SQLite database URL
        encryption_key: Optional encryption key
        
    Returns:
        Configured DatabaseManager instance
    """
    return DatabaseManager(database_url, encryption_key)