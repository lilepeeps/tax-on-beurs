#!/usr/bin/env python3
"""
Test additional foundation components including middleware and configuration.
"""
import sys
import os

# Add current directory to path for imports
sys.path.append('.')

from backend.src.main import create_app
from backend.src.middleware.security import SecurityMiddleware
from backend.src.middleware.session_management import SessionManagement
from config.app_config import DevelopmentConfig, TestingConfig, ProductionConfig

def test_configuration():
    """Test configuration system."""
    print("Testing configuration system...")
    
    try:
        # Test different configs
        configs = {
            'development': DevelopmentConfig,
            'testing': TestingConfig,
            'production': ProductionConfig
        }
        
        for name, config_class in configs.items():
            config = config_class()
            print(f"✓ {name.title()} config loaded successfully")
            
            # Validate required attributes
            required_attrs = ['SECRET_KEY', 'DATABASE_URL', 'DEBUG']
            for attr in required_attrs:
                if hasattr(config, attr):
                    value = getattr(config, attr)
                    if value is not None:
                        print(f"  ✓ {attr}: {'SET' if attr == 'SECRET_KEY' else value}")
                    else:
                        print(f"  ⚠ {attr}: None")
                else:
                    print(f"  ✗ {attr}: Missing")
        
        return True
    except Exception as e:
        print(f"✗ Configuration test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_middleware():
    """Test middleware initialization."""
    print("\nTesting middleware components...")
    
    try:
        app = create_app('development')
        
        # Test security middleware functionality
        with app.test_client() as client:
            # Test security headers
            response = client.get('/api/health/liveness')
            security_headers = [
                'X-Content-Type-Options',
                'X-Frame-Options', 
                'X-XSS-Protection',
                'Strict-Transport-Security',
                'Content-Security-Policy'
            ]
            
            for header in security_headers:
                if header in response.headers:
                    print(f"✓ Security header '{header}' present")
                else:
                    print(f"⚠ Security header '{header}' missing")
            
            # Test CORS headers for localhost
            response = client.options('/api/health', headers={'Origin': 'http://localhost:3000'})
            cors_headers = [
                'Access-Control-Allow-Origin',
                'Access-Control-Allow-Methods',
                'Access-Control-Allow-Headers'
            ]
            
            for header in cors_headers:
                if header in response.headers:
                    print(f"✓ CORS header '{header}' present")
                else:
                    print(f"⚠ CORS header '{header}' missing")
        
        print("✓ Middleware functionality tested")
        return True
    except Exception as e:
        print(f"✗ Middleware test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_error_handling():
    """Test error handling system."""
    print("\nTesting error handling...")
    
    try:
        app = create_app('development')
        
        with app.test_client() as client:
            # Test 404 error handling
            response = client.get('/nonexistent-endpoint')
            if response.status_code == 404:
                error_data = response.get_json()
                if error_data and 'error' in error_data:
                    print("✓ 404 error handling working")
                    print(f"  Error response: {error_data['error']}")
                else:
                    print("⚠ 404 returns status code but no JSON error structure")
            else:
                print(f"✗ 404 error handling failed: got status {response.status_code}")
                return False
        
        return True
    except Exception as e:
        print(f"✗ Error handling test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

def main():
    """Run all additional component tests."""
    print("=== ADDITIONAL FOUNDATION TESTING ===")
    
    config_ok = test_configuration()
    middleware_ok = test_middleware()  
    error_ok = test_error_handling()
    
    print(f"\n=== DETAILED RESULTS ===")
    print(f"Configuration System: {'✓ PASS' if config_ok else '✗ FAIL'}")
    print(f"Middleware System: {'✓ PASS' if middleware_ok else '✗ FAIL'}")
    print(f"Error Handling: {'✓ PASS' if error_ok else '✗ FAIL'}")
    print(f"Overall Additional Tests: {'✓ PASS' if config_ok and middleware_ok and error_ok else '✗ FAIL'}")

if __name__ == "__main__":
    main()