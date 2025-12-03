#!/usr/bin/env python3
"""
Test database connectivity and Flask app components.
"""
import sys
import os

# Add current directory to path for imports
sys.path.append('.')

from backend.src.main import create_app
from backend.src.database.db_manager import DatabaseManager
from sqlalchemy import text

def test_database():
    """Test database connectivity."""
    print("Testing database connectivity...")
    
    try:
        # Use same database URL as the app
        db_url = 'sqlite:///data/belgian_tax_automation.db'
        db_manager = DatabaseManager(db_url)
        print("✓ Database manager initialized")
        
        # Test basic connection by getting a session
        session = db_manager.get_session()
        print("✓ Database session created")
        
        # Test basic query
        result = session.execute(text("SELECT 1 as test")).fetchone()
        if result and result[0] == 1:
            print("✓ Database query test successful")
        else:
            print("✗ Database query test failed")
            session.close()
            return False
        
        # Test encryption functions if available
        if hasattr(db_manager, 'encrypt_data') and db_manager._cipher_suite:
            test_data = "test encryption"
            encrypted = db_manager.encrypt_data(test_data)
            decrypted = db_manager.decrypt_data(encrypted)
            if decrypted == test_data:
                print("✓ Database encryption/decryption working")
            else:
                print("⚠ Database encryption test failed")
        else:
            print("⚠ Database encryption not configured")
        
        session.close()
        print("✓ Database session closed successfully")
        
        return True
    except Exception as e:
        print(f"✗ Database test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_app_context():
    """Test Flask app context and health routes."""
    print("\nTesting Flask app context...")
    
    try:
        app = create_app('development')
        print("✓ Flask app created")
        
        with app.test_client() as client:
            print("✓ Test client created")
            
            # Test liveness endpoint
            response = client.get('/api/health/liveness')
            print(f"✓ Liveness endpoint: {response.status_code} - {response.get_json()}")
            
            # Test health endpoint  
            response = client.get('/api/health')
            print(f"✓ Health endpoint: {response.status_code} - {response.get_json()}")
            
            # Test readiness endpoint
            response = client.get('/api/health/readiness')
            print(f"✓ Readiness endpoint: {response.status_code} - {response.get_json()}")
        
        return True
    except Exception as e:
        print(f"✗ App context test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

def main():
    """Run all tests."""
    print("=== FOUNDATION TESTING ===")
    
    db_ok = test_database()
    app_ok = test_app_context()
    
    print(f"\n=== RESULTS ===")
    print(f"Database: {'✓ PASS' if db_ok else '✗ FAIL'}")
    print(f"Flask App: {'✓ PASS' if app_ok else '✗ FAIL'}")
    print(f"Overall: {'✓ PASS' if db_ok and app_ok else '✗ FAIL'}")

if __name__ == "__main__":
    main()