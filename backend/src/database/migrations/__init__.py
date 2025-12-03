"""
Database migration framework for Belgian Tax Form Browser Automation.

Provides versioned database schema updates with rollback capabilities.
"""

import os
import sqlite3
import logging
from typing import List, Optional, Dict, Any
from pathlib import Path
from datetime import datetime

logger = logging.getLogger(__name__)


class Migration:
    """Base migration class."""
    
    def __init__(self, version: str, description: str):
        self.version = version
        self.description = description
        self.timestamp = datetime.now()
    
    def up(self, connection: sqlite3.Connection) -> None:
        """Apply migration changes."""
        raise NotImplementedError("Migration must implement up() method")
    
    def down(self, connection: sqlite3.Connection) -> None:
        """Rollback migration changes."""
        raise NotImplementedError("Migration must implement down() method")


class MigrationManager:
    """Manages database migrations."""
    
    def __init__(self, database_path: str, migrations_dir: str = None):
        self.database_path = database_path
        self.migrations_dir = migrations_dir or os.path.join(
            os.path.dirname(__file__), "versions"
        )
        self._ensure_migrations_table()
    
    def _ensure_migrations_table(self) -> None:
        """Create migrations tracking table if it doesn't exist."""
        with sqlite3.connect(self.database_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS schema_migrations (
                    version VARCHAR(255) PRIMARY KEY,
                    description TEXT,
                    applied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            conn.commit()
    
    def get_applied_migrations(self) -> List[str]:
        """Get list of applied migration versions."""
        with sqlite3.connect(self.database_path) as conn:
            cursor = conn.execute(
                "SELECT version FROM schema_migrations ORDER BY version"
            )
            return [row[0] for row in cursor.fetchall()]
    
    def get_pending_migrations(self) -> List[str]:
        """Get list of pending migration versions."""
        all_migrations = self._discover_migrations()
        applied_migrations = set(self.get_applied_migrations())
        
        return [
            version for version in sorted(all_migrations.keys())
            if version not in applied_migrations
        ]
    
    def _discover_migrations(self) -> Dict[str, str]:
        """Discover migration files in the migrations directory."""
        migrations = {}
        migrations_path = Path(self.migrations_dir)
        
        if not migrations_path.exists():
            return migrations
        
        for migration_file in migrations_path.glob("*.py"):
            if migration_file.name.startswith("__"):
                continue
            
            # Extract version from filename (format: 001_description.py)
            version = migration_file.stem.split("_")[0]
            migrations[version] = str(migration_file)
        
        return migrations
    
    def apply_migration(self, version: str) -> bool:
        """Apply a specific migration."""
        try:
            migrations = self._discover_migrations()
            if version not in migrations:
                logger.error(f"Migration {version} not found")
                return False
            
            # Load migration module
            migration_module = self._load_migration_module(migrations[version])
            if not migration_module:
                return False
            
            # Apply migration
            with sqlite3.connect(self.database_path) as conn:
                migration_module.up(conn)
                
                # Record migration as applied
                conn.execute(
                    "INSERT INTO schema_migrations (version, description) VALUES (?, ?)",
                    (version, getattr(migration_module, 'description', f"Migration {version}"))
                )
                conn.commit()
            
            logger.info(f"Applied migration {version}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to apply migration {version}: {e}")
            return False
    
    def rollback_migration(self, version: str) -> bool:
        """Rollback a specific migration."""
        try:
            migrations = self._discover_migrations()
            if version not in migrations:
                logger.error(f"Migration {version} not found")
                return False
            
            # Check if migration is applied
            applied_migrations = self.get_applied_migrations()
            if version not in applied_migrations:
                logger.warning(f"Migration {version} is not applied")
                return True
            
            # Load migration module
            migration_module = self._load_migration_module(migrations[version])
            if not migration_module:
                return False
            
            # Rollback migration
            with sqlite3.connect(self.database_path) as conn:
                migration_module.down(conn)
                
                # Remove migration record
                conn.execute(
                    "DELETE FROM schema_migrations WHERE version = ?",
                    (version,)
                )
                conn.commit()
            
            logger.info(f"Rolled back migration {version}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to rollback migration {version}: {e}")
            return False
    
    def migrate_up(self, target_version: str = None) -> bool:
        """Apply all pending migrations up to target version."""
        try:
            pending_migrations = self.get_pending_migrations()
            
            if target_version:
                # Filter to migrations up to target
                pending_migrations = [
                    v for v in pending_migrations 
                    if v <= target_version
                ]
            
            if not pending_migrations:
                logger.info("No pending migrations")
                return True
            
            logger.info(f"Applying {len(pending_migrations)} migrations")
            
            for version in pending_migrations:
                if not self.apply_migration(version):
                    return False
            
            logger.info("All migrations applied successfully")
            return True
            
        except Exception as e:
            logger.error(f"Migration failed: {e}")
            return False
    
    def migrate_down(self, target_version: str) -> bool:
        """Rollback migrations down to target version."""
        try:
            applied_migrations = self.get_applied_migrations()
            
            # Filter to migrations after target
            migrations_to_rollback = [
                v for v in reversed(applied_migrations)
                if v > target_version
            ]
            
            if not migrations_to_rollback:
                logger.info("No migrations to rollback")
                return True
            
            logger.info(f"Rolling back {len(migrations_to_rollback)} migrations")
            
            for version in migrations_to_rollback:
                if not self.rollback_migration(version):
                    return False
            
            logger.info("All migrations rolled back successfully")
            return True
            
        except Exception as e:
            logger.error(f"Rollback failed: {e}")
            return False
    
    def _load_migration_module(self, migration_path: str):
        """Load a migration module from file path."""
        try:
            import importlib.util
            
            spec = importlib.util.spec_from_file_location(
                "migration", migration_path
            )
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            
            return module
            
        except Exception as e:
            logger.error(f"Failed to load migration module {migration_path}: {e}")
            return None
    
    def get_migration_status(self) -> Dict[str, Any]:
        """Get current migration status."""
        applied_migrations = self.get_applied_migrations()
        pending_migrations = self.get_pending_migrations()
        
        return {
            "applied_count": len(applied_migrations),
            "pending_count": len(pending_migrations),
            "applied_migrations": applied_migrations,
            "pending_migrations": pending_migrations,
            "current_version": applied_migrations[-1] if applied_migrations else None
        }


def create_migration_manager(database_path: str) -> MigrationManager:
    """Create migration manager instance."""
    return MigrationManager(database_path)