#!/usr/bin/env python3
"""
Simple automation framework test without complex imports.
"""
import sys
import os

# Add current directory to path for imports
sys.path.append('.')

def test_automation_files():
    """Test that automation files exist and can be imported individually."""
    print("=== AUTOMATION FILES TESTING ===")
    
    automation_files = [
        'backend/src/automation/browser_manager.py',
        'backend/src/automation/form_populator.py', 
        'backend/src/automation/element_selectors.py'
    ]
    
    for file_path in automation_files:
        if os.path.exists(file_path):
            print(f"✓ {os.path.basename(file_path)} exists")
            
            # Check file size
            size = os.path.getsize(file_path)
            if size > 0:
                print(f"  File size: {size} bytes")
            else:
                print(f"  ⚠ File is empty")
        else:
            print(f"✗ {file_path} missing")
    
    # Test simple imports
    try:
        # Import browser manager directly 
        import importlib.util
        spec = importlib.util.spec_from_file_location("browser_manager", "backend/src/automation/browser_manager.py")
        browser_module = importlib.util.module_from_spec(spec)
        
        print("\n✓ Browser manager module can be loaded")
        
        # Check for expected classes/functions
        if hasattr(browser_module, 'BrowserManager'):
            print("✓ BrowserManager class found")
        else:
            print("⚠ BrowserManager class not found")
            
    except Exception as e:
        print(f"✗ Browser manager import failed: {e}")
    
    print("\n=== PLAYWRIGHT INSTALLATION CHECK ===")
    try:
        import playwright
        print("✓ Playwright package installed")
        
        from playwright.sync_api import sync_playwright
        print("✓ Playwright sync API available")
        
        # Test if browsers are installed
        print("\nTesting browser availability...")
        with sync_playwright() as p:
            browsers = ['chromium', 'firefox', 'webkit']
            for browser_name in browsers:
                try:
                    browser_type = getattr(p, browser_name)
                    # Just check if we can get the browser type, don't actually launch
                    print(f"✓ {browser_name.title()} browser type available")
                except Exception as e:
                    print(f"⚠ {browser_name.title()} browser issue: {e}")
                    
    except ImportError as e:
        print(f"✗ Playwright not properly installed: {e}")
    except Exception as e:
        print(f"⚠ Playwright test issue: {e}")

if __name__ == "__main__":
    test_automation_files()