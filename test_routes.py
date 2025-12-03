#!/usr/bin/env python3
"""
Test script to check available routes in Flask application.
"""
import sys
import os

# Add current directory to path for imports
sys.path.append('.')

from backend.src.main import create_app

def main():
    """Test Flask application routes."""
    print("Testing Flask application routes...")
    
    # Create app
    app = create_app('development')
    
    print("\nAvailable routes:")
    for rule in app.url_map.iter_rules():
        print(f"  {rule.rule:<30} - {list(rule.methods)}")
    
    print("\nTesting with app context...")
    with app.app_context():
        print("App context established successfully")

if __name__ == "__main__":
    main()