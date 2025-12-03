#!/usr/bin/env python3
"""
Simple foundation validation test without Unicode characters.
"""
import sys
import os

# Add current directory to path for imports
sys.path.append('.')

def main():
    """Run simple foundation validation."""
    print("HVECORE FOUNDATION VALIDATION")
    print("=============================")
    
    print("\n1. Testing Flask Application Creation...")
    try:
        from backend.src.main import create_app
        app = create_app('development')
        print("PASS: Flask application created successfully")
        
        # Test health endpoints
        with app.test_client() as client:
            response = client.get('/api/health/liveness')
            if response.status_code == 200:
                print("PASS: Health endpoint responding")
            else:
                print(f"FAIL: Health endpoint status {response.status_code}")
                
    except Exception as e:
        print(f"FAIL: Flask application error - {e}")
    
    print("\n2. Testing Database Connectivity...")
    try:
        from backend.src.database.db_manager import DatabaseManager
        from sqlalchemy import text
        
        db_manager = DatabaseManager('sqlite:///data/belgian_tax_automation.db')
        session = db_manager.get_session()
        result = session.execute(text("SELECT 1")).fetchone()
        session.close()
        
        if result and result[0] == 1:
            print("PASS: Database connection successful")
        else:
            print("FAIL: Database query failed")
    except Exception as e:
        print(f"FAIL: Database error - {e}")
    
    print("\n3. Testing Configuration System...")
    try:
        from config.app_config import DevelopmentConfig
        config = DevelopmentConfig()
        
        if config.SECRET_KEY and config.DATABASE_URL:
            print("PASS: Configuration system working")
        else:
            print("FAIL: Configuration missing required settings")
    except Exception as e:
        print(f"FAIL: Configuration error - {e}")
    
    print("\n4. Testing Middleware System...")
    try:
        from backend.src.middleware.security import SecurityMiddleware
        from backend.src.middleware.session_management import SessionManagement
        
        app = create_app('development')
        with app.test_client() as client:
            response = client.get('/api/health/liveness')
            
            # Check for security headers
            headers_found = sum([
                'X-Content-Type-Options' in response.headers,
                'X-Frame-Options' in response.headers,
                'X-XSS-Protection' in response.headers
            ])
            
            if headers_found >= 2:
                print("PASS: Security middleware working")
            else:
                print("FAIL: Security headers missing")
                
    except Exception as e:
        print(f"FAIL: Middleware error - {e}")
    
    print("\n5. Testing Automation Framework...")
    try:
        import playwright
        from playwright.sync_api import sync_playwright
        
        with sync_playwright() as p:
            # Just test that we can access browser types
            chromium_available = hasattr(p, 'chromium')
            if chromium_available:
                print("PASS: Playwright automation framework ready")
            else:
                print("FAIL: Playwright browser types not available")
    except Exception as e:
        print(f"FAIL: Automation framework error - {e}")
    
    print("\n=============================")
    print("FOUNDATION VALIDATION COMPLETE")
    print("=============================")

if __name__ == "__main__":
    main()