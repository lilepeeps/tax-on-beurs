#!/usr/bin/env python3
"""
Flask server startup script with route debugging.
"""
import sys
import os

# Add current directory to path for imports
sys.path.append('.')

from backend.src.main import create_app

def main():
    """Start Flask application with debugging."""
    print("Creating Flask application...")
    
    # Create app
    app = create_app('development')
    
    print("\nRegistered routes:")
    for rule in app.url_map.iter_rules():
        print(f"  {rule.rule:<30} - {list(rule.methods)}")
    
    print(f"\nStarting Flask server on http://localhost:8000...")
    print("Health endpoints should be available at:")
    print("  - http://localhost:8000/api/health")
    print("  - http://localhost:8000/api/health/readiness") 
    print("  - http://localhost:8000/api/health/liveness")
    print("\nPress Ctrl+C to stop the server")
    
    app.run(host='127.0.0.1', port=8000, debug=False)

if __name__ == "__main__":
    main()