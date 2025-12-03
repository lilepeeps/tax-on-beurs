#!/usr/bin/env python3
"""
Comprehensive foundation testing summary for HVECORE.
"""
import sys
import os
import subprocess
from datetime import datetime

# Add current directory to path for imports
sys.path.append('.')

def test_python_environment():
    """Test Python environment setup."""
    print("=== PYTHON ENVIRONMENT ===")
    
    try:
        # Python version
        python_version = sys.version.split()[0]
        print(f"✓ Python version: {python_version}")
        
        # Virtual environment
        if hasattr(sys, 'real_prefix') or (hasattr(sys, 'base_prefix') and sys.base_prefix != sys.prefix):
            print("✓ Virtual environment active")
            print(f"  Environment path: {sys.prefix}")
        else:
            print("⚠ Virtual environment not detected")
        
        # Key packages
        required_packages = ['flask', 'sqlalchemy', 'playwright', 'cryptography']
        for package in required_packages:
            try:
                __import__(package)
                print(f"✓ {package} installed")
            except ImportError:
                print(f"✗ {package} missing")
        
        return True
    except Exception as e:
        print(f"✗ Python environment test failed: {e}")
        return False

def test_project_structure():
    """Test project structure."""
    print("\n=== PROJECT STRUCTURE ===")
    
    required_dirs = [
        'backend/src',
        'backend/src/api',
        'backend/src/database',
        'backend/src/middleware',
        'backend/src/automation',
        'backend/src/utils',
        'config',
        'data',
        'frontend',
        'tests'
    ]
    
    all_exist = True
    for dir_path in required_dirs:
        if os.path.exists(dir_path):
            print(f"✓ {dir_path}/ exists")
        else:
            print(f"✗ {dir_path}/ missing")
            all_exist = False
    
    return all_exist

def test_core_files():
    """Test core application files."""
    print("\n=== CORE APPLICATION FILES ===")
    
    core_files = {
        'backend/src/main.py': 'Flask application factory',
        'config/app_config.py': 'Configuration system',
        'backend/src/database/db_manager.py': 'Database manager',
        'backend/src/middleware/security.py': 'Security middleware',
        'backend/src/middleware/session_management.py': 'Session middleware',
        'backend/src/utils/error_handler.py': 'Error handler'
    }
    
    all_exist = True
    for file_path, description in core_files.items():
        if os.path.exists(file_path):
            size = os.path.getsize(file_path)
            print(f"✓ {file_path} ({description}) - {size} bytes")
        else:
            print(f"✗ {file_path} ({description}) missing")
            all_exist = False
    
    return all_exist

def run_foundation_tests():
    """Run the foundation test script."""
    print("\n=== FOUNDATION FUNCTIONALITY TEST ===")
    
    try:
        result = subprocess.run([
            sys.executable, 'test_foundation.py'
        ], capture_output=True, text=True, timeout=30)
        
        if result.returncode == 0:
            print("✓ Foundation tests PASSED")
            # Print the results summary
            lines = result.stdout.split('\n')
            for line in lines:
                if 'RESULTS' in line or line.startswith('Database:') or line.startswith('Flask App:') or line.startswith('Overall:'):
                    print(f"  {line}")
            return True
        else:
            print("✗ Foundation tests FAILED")
            print(f"  Error: {result.stderr}")
            return False
            
    except FileNotFoundError:
        print("⚠ Foundation test script not found")
        return False
    except subprocess.TimeoutExpired:
        print("⚠ Foundation tests timed out")
        return False
    except Exception as e:
        print(f"⚠ Foundation test error: {e}")
        return False

def run_additional_tests():
    """Run the additional component tests."""
    print("\n=== ADDITIONAL COMPONENTS TEST ===")
    
    try:
        result = subprocess.run([
            sys.executable, 'test_additional_components.py'
        ], capture_output=True, text=True, timeout=30)
        
        if result.returncode == 0:
            print("✓ Additional component tests PASSED")
            # Print the results summary
            lines = result.stdout.split('\n')
            for line in lines:
                if 'RESULTS' in line or 'Configuration System:' in line or 'Middleware System:' in line or 'Error Handling:' in line or 'Overall Additional Tests:' in line:
                    print(f"  {line}")
            return True
        else:
            print("✗ Additional component tests FAILED")
            return False
            
    except FileNotFoundError:
        print("⚠ Additional component test script not found")
        return False
    except subprocess.TimeoutExpired:
        print("⚠ Additional component tests timed out")
        return False
    except Exception as e:
        print(f"⚠ Additional component test error: {e}")
        return False

def generate_summary():
    """Generate comprehensive testing summary."""
    print("\n" + "="*60)
    print("COMPREHENSIVE FOUNDATION TESTING SUMMARY")
    print("="*60)
    print(f"Test Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"Project: HVECORE - Belgian Tax Form Browser Automation")
    
    # Run all tests
    env_ok = test_python_environment()
    structure_ok = test_project_structure() 
    files_ok = test_core_files()
    foundation_ok = run_foundation_tests()
    additional_ok = run_additional_tests()
    
    print("\n" + "="*60)
    print("FINAL RESULTS")
    print("="*60)
    print(f"Python Environment: {'✓ PASS' if env_ok else '✗ FAIL'}")
    print(f"Project Structure: {'✓ PASS' if structure_ok else '✗ FAIL'}")
    print(f"Core Files: {'✓ PASS' if files_ok else '✗ FAIL'}")
    print(f"Foundation Functionality: {'✓ PASS' if foundation_ok else '✗ FAIL'}")
    print(f"Additional Components: {'✓ PASS' if additional_ok else '✗ FAIL'}")
    
    overall_status = all([env_ok, structure_ok, files_ok, foundation_ok, additional_ok])
    print(f"\nOVERALL FOUNDATION STATUS: {'🎉 FULLY OPERATIONAL' if overall_status else '⚠ NEEDS ATTENTION'}")
    
    if overall_status:
        print("\n✓ The HVECORE foundation is ready for User Story implementation!")
        print("✓ All core systems are functional and properly integrated")
        print("✓ Flask application, database, middleware, and automation framework are operational")
    else:
        print("\n⚠ Some foundation components need attention before proceeding")
        print("  Please review the failed tests above")
    
    return overall_status

if __name__ == "__main__":
    generate_summary()