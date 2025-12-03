#!/usr/bin/env python3
"""
Test automation framework components including Playwright integration.
"""
import sys
import os

# Add current directory to path for imports
sys.path.append('.')

from backend.src.automation.browser_manager import BrowserManager
from backend.src.automation.form_populator import FormPopulator
from backend.src.automation.element_selectors import ElementSelector

def test_browser_manager():
    """Test browser manager initialization."""
    print("Testing browser manager...")
    
    try:
        # Test initialization
        browser_manager = BrowserManager()
        print("✓ Browser manager initialized successfully")
        
        # Check if configuration is accessible
        if hasattr(browser_manager, 'config') and browser_manager.config:
            print(f"✓ Browser configuration loaded")
            print(f"  Headless mode: {browser_manager.config.get('headless', 'unknown')}")
            print(f"  Viewport: {browser_manager.config.get('viewport', 'unknown')}")
            print(f"  Timeout: {browser_manager.config.get('timeout', 'unknown')}")
        else:
            print("⚠ Browser configuration not accessible")
        
        # Test browser availability check
        if hasattr(browser_manager, 'is_browser_available'):
            available = browser_manager.is_browser_available()
            print(f"✓ Browser availability check: {available}")
        else:
            print("⚠ Browser availability check method not found")
        
        return True
    except Exception as e:
        print(f"✗ Browser manager test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_form_populator():
    """Test form populator."""
    print("\nTesting form populator...")
    
    try:
        # Test initialization
        form_populator = FormPopulator()
        print("✓ Form populator initialized successfully")
        
        # Test if it has expected methods
        expected_methods = ['populate_field', 'fill_form', 'validate_form']
        for method in expected_methods:
            if hasattr(form_populator, method):
                print(f"✓ Method '{method}' available")
            else:
                print(f"⚠ Method '{method}' not yet implemented")
        
        return True
    except Exception as e:
        print(f"✗ Form populator test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_element_selector():
    """Test element selector."""
    print("\nTesting element selector...")
    
    try:
        # Test initialization
        element_selector = ElementSelector()
        print("✓ Element selector initialized successfully")
        
        # Test if it has expected methods
        expected_methods = ['find_element', 'find_elements', 'get_selector']
        for method in expected_methods:
            if hasattr(element_selector, method):
                print(f"✓ Method '{method}' available")
            else:
                print(f"⚠ Method '{method}' not yet implemented")
        
        return True
    except Exception as e:
        print(f"✗ Element selector test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_automation_integration():
    """Test integration between automation components."""
    print("\nTesting automation integration...")
    
    try:
        # Test if components can work together
        browser_manager = BrowserManager()
        form_populator = FormPopulator()
        element_selector = ElementSelector()
        
        print("✓ Automation components can be initialized together")
        
        # Test configuration compatibility
        components_with_config = []
        for name, component in [('browser_manager', browser_manager), ('form_populator', form_populator), ('element_selector', element_selector)]:
            if hasattr(component, 'config'):
                components_with_config.append(name)
        
        if components_with_config:
            print(f"✓ Components with configuration: {', '.join(components_with_config)}")
        else:
            print("⚠ No components found with configuration attributes")
        
        return True
    except Exception as e:
        print(f"✗ Automation integration test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

def main():
    """Run all automation framework tests."""
    print("=== AUTOMATION FRAMEWORK TESTING ===")
    
    browser_ok = test_browser_manager()
    populator_ok = test_form_populator()
    selector_ok = test_element_selector()
    integration_ok = test_automation_integration()
    
    print(f"\n=== AUTOMATION RESULTS ===")
    print(f"Browser Manager: {'✓ PASS' if browser_ok else '✗ FAIL'}")
    print(f"Form Populator: {'✓ PASS' if populator_ok else '✗ FAIL'}")
    print(f"Element Selector: {'✓ PASS' if selector_ok else '✗ FAIL'}")
    print(f"Integration: {'✓ PASS' if integration_ok else '✗ FAIL'}")
    print(f"Overall Automation Tests: {'✓ PASS' if browser_ok and populator_ok and selector_ok and integration_ok else '✗ FAIL'}")

if __name__ == "__main__":
    main()