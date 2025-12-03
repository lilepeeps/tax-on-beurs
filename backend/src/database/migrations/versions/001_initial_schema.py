"""
Initial database schema migration.
Creates core tables for Belgian Tax Form Browser Automation.
"""

import sqlite3
from typing import List

description = "Initial database schema with core tables"


def up(connection: sqlite3.Connection) -> None:
    """Create initial database schema."""
    cursor = connection.cursor()
    
    # Enable foreign key constraints
    cursor.execute("PRAGMA foreign_keys = ON")
    
    # Create tables in dependency order
    _create_user_sessions_table(cursor)
    _create_stock_transaction_tax_declarations_table(cursor)
    _create_form_mappings_table(cursor)
    _create_automation_sessions_table(cursor)
    _create_audit_entries_table(cursor)
    
    # Create indexes for performance
    _create_indexes(cursor)
    
    connection.commit()


def down(connection: sqlite3.Connection) -> None:
    """Drop all tables."""
    cursor = connection.cursor()
    
    # Drop tables in reverse dependency order
    tables = [
        "audit_entries",
        "automation_sessions", 
        "form_mappings",
        "stock_transaction_tax_declarations",
        "user_sessions"
    ]
    
    for table in tables:
        cursor.execute(f"DROP TABLE IF EXISTS {table}")
    
    connection.commit()


def _create_user_sessions_table(cursor: sqlite3.Cursor) -> None:
    """Create user_sessions table."""
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS user_sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id VARCHAR(255) NOT NULL UNIQUE,
            ip_address VARCHAR(45),
            user_agent TEXT,
            csrf_token VARCHAR(255),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            expires_at TIMESTAMP,
            last_activity TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            is_active BOOLEAN DEFAULT 1,
            
            CONSTRAINT check_session_active CHECK (is_active IN (0, 1)),
            CONSTRAINT check_expires_after_created CHECK (expires_at > created_at)
        )
    """)


def _create_stock_transaction_tax_declarations_table(cursor: sqlite3.Cursor) -> None:
    """Create stock_transaction_tax_declarations table."""
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS stock_transaction_tax_declarations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id VARCHAR(255),
            
            -- Belgian tax form fields
            taxpayer_name VARCHAR(255) NOT NULL,
            taxpayer_id VARCHAR(50) NOT NULL,
            tax_year INTEGER NOT NULL,
            declaration_type VARCHAR(50) DEFAULT 'STOCK_TRANSACTION',
            
            -- Transaction details
            transaction_date DATE NOT NULL,
            stock_symbol VARCHAR(20) NOT NULL,
            stock_name VARCHAR(255),
            isin_code VARCHAR(12),
            transaction_type VARCHAR(20) NOT NULL,
            quantity INTEGER NOT NULL,
            unit_price REAL NOT NULL,
            total_amount REAL NOT NULL,
            currency VARCHAR(3) DEFAULT 'EUR',
            exchange_rate REAL DEFAULT 1.0,
            
            -- Tax calculations
            transaction_tax_rate REAL DEFAULT 0.0035,
            transaction_tax_amount REAL DEFAULT 0.0,
            stock_tax_rate REAL DEFAULT 0.15,
            stock_tax_amount REAL DEFAULT 0.0,
            bond_tax_rate REAL DEFAULT 0.0,
            bond_tax_amount REAL DEFAULT 0.0,
            
            -- Status and metadata
            status VARCHAR(20) DEFAULT 'PENDING',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            submitted_at TIMESTAMP,
            
            -- Government response
            confirmation_number VARCHAR(50),
            government_response TEXT,
            
            FOREIGN KEY (session_id) REFERENCES user_sessions(session_id),
            
            CONSTRAINT check_tax_year_valid CHECK (tax_year >= 2020 AND tax_year <= 2030),
            CONSTRAINT check_transaction_type CHECK (transaction_type IN ('BUY', 'SELL')),
            CONSTRAINT check_quantity_positive CHECK (quantity > 0),
            CONSTRAINT check_unit_price_positive CHECK (unit_price > 0),
            CONSTRAINT check_total_amount_positive CHECK (total_amount > 0),
            CONSTRAINT check_currency_code CHECK (LENGTH(currency) = 3),
            CONSTRAINT check_exchange_rate_positive CHECK (exchange_rate > 0),
            CONSTRAINT check_status_valid CHECK (status IN ('PENDING', 'PROCESSING', 'COMPLETED', 'FAILED', 'CANCELLED'))
        )
    """)


def _create_form_mappings_table(cursor: sqlite3.Cursor) -> None:
    """Create form_mappings table."""
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS form_mappings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            form_name VARCHAR(255) NOT NULL,
            field_name VARCHAR(255) NOT NULL,
            css_selector TEXT,
            xpath_selector TEXT,
            element_type VARCHAR(50) DEFAULT 'input',
            validation_pattern TEXT,
            required BOOLEAN DEFAULT 0,
            data_type VARCHAR(50) DEFAULT 'string',
            default_value TEXT,
            description TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            is_active BOOLEAN DEFAULT 1,
            
            UNIQUE(form_name, field_name),
            
            CONSTRAINT check_has_selector CHECK (
                css_selector IS NOT NULL OR xpath_selector IS NOT NULL
            ),
            CONSTRAINT check_element_type CHECK (
                element_type IN ('input', 'select', 'textarea', 'button', 'checkbox', 'radio')
            ),
            CONSTRAINT check_data_type CHECK (
                data_type IN ('string', 'number', 'date', 'boolean', 'email', 'phone')
            ),
            CONSTRAINT check_required_flag CHECK (required IN (0, 1)),
            CONSTRAINT check_active_flag CHECK (is_active IN (0, 1))
        )
    """)


def _create_automation_sessions_table(cursor: sqlite3.Cursor) -> None:
    """Create automation_sessions table."""
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS automation_sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id VARCHAR(255) NOT NULL UNIQUE,
            user_session_id VARCHAR(255),
            declaration_id INTEGER,
            
            -- Session configuration
            browser_type VARCHAR(20) DEFAULT 'chrome',
            headless BOOLEAN DEFAULT 0,
            target_url TEXT,
            form_mapping_name VARCHAR(255),
            
            -- Progress tracking
            status VARCHAR(20) DEFAULT 'PENDING',
            current_step VARCHAR(255),
            progress_percentage INTEGER DEFAULT 0,
            total_transactions INTEGER DEFAULT 0,
            successful_transactions INTEGER DEFAULT 0,
            failed_transactions INTEGER DEFAULT 0,
            
            -- Timing
            started_at TIMESTAMP,
            completed_at TIMESTAMP,
            estimated_duration INTEGER,
            
            -- Results and errors
            success_details TEXT,
            error_details TEXT,
            screenshot_path TEXT,
            
            -- Metadata
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            
            FOREIGN KEY (user_session_id) REFERENCES user_sessions(session_id),
            FOREIGN KEY (declaration_id) REFERENCES stock_transaction_tax_declarations(id),
            
            CONSTRAINT check_browser_type CHECK (browser_type IN ('chrome', 'firefox', 'edge')),
            CONSTRAINT check_headless_flag CHECK (headless IN (0, 1)),
            CONSTRAINT check_status_valid CHECK (status IN ('PENDING', 'RUNNING', 'COMPLETED', 'FAILED', 'CANCELLED')),
            CONSTRAINT check_progress_range CHECK (progress_percentage >= 0 AND progress_percentage <= 100),
            CONSTRAINT check_total_transactions_positive CHECK (total_transactions >= 0),
            CONSTRAINT check_successful_transactions_positive CHECK (successful_transactions >= 0),
            CONSTRAINT check_failed_transactions_positive CHECK (failed_transactions >= 0),
            CONSTRAINT check_successful_plus_failed_le_total CHECK (successful_transactions + failed_transactions <= total_transactions),
            CONSTRAINT check_completed_after_started CHECK (completed_at IS NULL OR completed_at >= started_at)
        )
    """)


def _create_audit_entries_table(cursor: sqlite3.Cursor) -> None:
    """Create audit_entries table."""
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS audit_entries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id VARCHAR(255),
            automation_session_id VARCHAR(255),
            
            -- Event details
            event_type VARCHAR(50) NOT NULL,
            event_category VARCHAR(50) DEFAULT 'USER_ACTION',
            description TEXT NOT NULL,
            
            -- Context
            ip_address VARCHAR(45),
            user_agent TEXT,
            request_id VARCHAR(255),
            
            -- Data (non-sensitive)
            metadata TEXT,
            
            -- Timing
            timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            
            FOREIGN KEY (session_id) REFERENCES user_sessions(session_id),
            FOREIGN KEY (automation_session_id) REFERENCES automation_sessions(session_id),
            
            CONSTRAINT check_event_type CHECK (
                event_type IN (
                    'SESSION_START', 'SESSION_END', 'DATA_ENTRY', 'VALIDATION_ERROR',
                    'AUTOMATION_START', 'AUTOMATION_PAUSE', 'AUTOMATION_RESUME', 
                    'AUTOMATION_COMPLETE', 'AUTOMATION_ERROR', 'FORM_SUBMIT',
                    'DATA_EXPORT', 'CONFIGURATION_CHANGE'
                )
            ),
            CONSTRAINT check_event_category CHECK (
                event_category IN ('USER_ACTION', 'SYSTEM_EVENT', 'SECURITY_EVENT', 'ERROR_EVENT')
            )
        )
    """)


def _create_indexes(cursor: sqlite3.Cursor) -> None:
    """Create indexes for performance."""
    indexes = [
        # User sessions
        "CREATE INDEX IF NOT EXISTS idx_user_sessions_session_id ON user_sessions(session_id)",
        "CREATE INDEX IF NOT EXISTS idx_user_sessions_created_at ON user_sessions(created_at)",
        "CREATE INDEX IF NOT EXISTS idx_user_sessions_active ON user_sessions(is_active, expires_at)",
        
        # Stock transactions
        "CREATE INDEX IF NOT EXISTS idx_declarations_session_id ON stock_transaction_tax_declarations(session_id)",
        "CREATE INDEX IF NOT EXISTS idx_declarations_taxpayer ON stock_transaction_tax_declarations(taxpayer_id, tax_year)",
        "CREATE INDEX IF NOT EXISTS idx_declarations_status ON stock_transaction_tax_declarations(status)",
        "CREATE INDEX IF NOT EXISTS idx_declarations_created_at ON stock_transaction_tax_declarations(created_at)",
        
        # Form mappings
        "CREATE INDEX IF NOT EXISTS idx_form_mappings_form_name ON form_mappings(form_name)",
        "CREATE INDEX IF NOT EXISTS idx_form_mappings_active ON form_mappings(is_active)",
        
        # Automation sessions
        "CREATE INDEX IF NOT EXISTS idx_automation_sessions_session_id ON automation_sessions(session_id)",
        "CREATE INDEX IF NOT EXISTS idx_automation_sessions_user_session ON automation_sessions(user_session_id)",
        "CREATE INDEX IF NOT EXISTS idx_automation_sessions_status ON automation_sessions(status)",
        "CREATE INDEX IF NOT EXISTS idx_automation_sessions_created_at ON automation_sessions(created_at)",
        
        # Audit entries
        "CREATE INDEX IF NOT EXISTS idx_audit_entries_session_id ON audit_entries(session_id)",
        "CREATE INDEX IF NOT EXISTS idx_audit_entries_automation_session ON audit_entries(automation_session_id)",
        "CREATE INDEX IF NOT EXISTS idx_audit_entries_event_type ON audit_entries(event_type)",
        "CREATE INDEX IF NOT EXISTS idx_audit_entries_timestamp ON audit_entries(timestamp)",
        "CREATE INDEX IF NOT EXISTS idx_audit_entries_category ON audit_entries(event_category)"
    ]
    
    for index_sql in indexes:
        cursor.execute(index_sql)