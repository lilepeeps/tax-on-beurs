"""
Automation Routes - Flask REST Endpoints for Browser Automation

This module provides REST API endpoints for managing browser automation sessions,
including session creation, control (start/pause/resume/cancel), status monitoring,
and real-time progress updates.
"""

import asyncio
import json
import uuid
from datetime import datetime
from typing import Dict, List, Optional, Any
from flask import Blueprint, request, jsonify, Response
from functools import wraps
import logging

# Local imports
from models.automation_session import (
    AutomationSession, SessionStatus, SessionType, SessionConfiguration,
    create_single_transaction_session, create_bulk_import_session
)
from models.form_mapping import FormMappingManager
from services.automation_service import automation_service, BrowserAutomationError, SessionNotFoundError
from automation.form_populator import FormPopulator, create_belgian_stock_form_populator
from utils.error_handler import handle_api_error
from middleware.security import require_session, rate_limit


# Create Blueprint
automation_bp = Blueprint('automation', __name__, url_prefix='/api/automation')

# Setup logging
logger = logging.getLogger(__name__)

# Global form mapping manager
form_mapping_manager = FormMappingManager()


def async_route(f):
    """Decorator to handle async functions in Flask routes"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            return loop.run_until_complete(f(*args, **kwargs))
        finally:
            loop.close()
    return decorated_function


@automation_bp.route('/health', methods=['GET'])
def health_check():
    """Health check endpoint for automation service"""
    try:
        status = {
            'status': 'healthy',
            'service': 'automation',
            'timestamp': datetime.now().isoformat(),
            'playwright_available': True,  # Will be checked during service init
            'active_sessions': len(automation_service.active_sessions),
            'version': '1.0.0'
        }
        
        return jsonify(status), 200
        
    except Exception as e:
        logger.error(f"Health check failed: {str(e)}")
        return jsonify({
            'status': 'unhealthy',
            'error': str(e),
            'timestamp': datetime.now().isoformat()
        }), 500


@automation_bp.route('/sessions', methods=['POST'])
@require_session
@rate_limit(limit=10, window=60)  # 10 sessions per minute
def create_session():
    """Create a new automation session"""
    try:
        data = request.get_json()
        
        if not data:
            return jsonify({'error': 'Request body required'}), 400
        
        # Validate required fields
        required_fields = ['session_type', 'form_mapping_id', 'target_url', 'transaction_data']
        for field in required_fields:
            if field not in data:
                return jsonify({'error': f'Missing required field: {field}'}), 400
        
        session_type = data['session_type'].upper()
        form_mapping_id = data['form_mapping_id']
        target_url = data['target_url']
        transaction_data = data['transaction_data']
        
        # Validate session type
        if session_type not in [t.value.upper() for t in SessionType]:
            return jsonify({'error': f'Invalid session type: {session_type}'}), 400
        
        # Validate form mapping exists
        form_mapping = form_mapping_manager.load_mapping(form_mapping_id)
        if not form_mapping:
            return jsonify({'error': f'Form mapping not found: {form_mapping_id}'}), 400
        
        # Create browser configuration
        browser_config = SessionConfiguration()
        if 'browser_config' in data:
            config_data = data['browser_config']
            browser_config = SessionConfiguration.from_dict(config_data)
        
        # Create session based on type
        if session_type == SessionType.SINGLE_TRANSACTION.value.upper():
            session = create_single_transaction_session(
                form_mapping_id=form_mapping_id,
                target_url=target_url,
                transaction_data=transaction_data,
                browser_config=browser_config
            )
        elif session_type == SessionType.BULK_IMPORT.value.upper():
            # For bulk import, transaction_data should contain list of transactions
            transactions = transaction_data.get('transactions', [])
            if not transactions:
                return jsonify({'error': 'Transactions list required for bulk import'}), 400
            
            session = create_bulk_import_session(
                form_mapping_id=form_mapping_id,
                target_url=target_url,
                transactions=transactions,
                browser_config=browser_config
            )
        else:
            return jsonify({'error': f'Unsupported session type: {session_type}'}), 400
        
        # Enhance session with form populator validation
        try:
            form_populator = FormPopulator(form_mapping)
            if session_type == SessionType.SINGLE_TRANSACTION.value.upper():
                populated_fields = form_populator.populate_form(transaction_data)
                validation_summary = form_populator.validate_all_fields(populated_fields)
                
                # Add validation results to session
                session.form_data_filled = {
                    'validation': validation_summary,
                    'populated_fields': {k: v.formatted_value for k, v in populated_fields.items()},
                    'completion_percentage': form_populator.get_completion_percentage(populated_fields)
                }
                
                # Update actions with form populator results
                enhanced_actions = form_populator.create_automation_actions(populated_fields)
                if enhanced_actions:
                    session.actions = enhanced_actions
        
        except Exception as e:
            logger.warning(f"Form validation enhancement failed: {str(e)}")
            # Continue without enhanced validation
        
        # Register session with automation service (async)
        async def register_session():
            await automation_service.initialize()
            session_id = await automation_service.create_session(session)
            return session_id
        
        try:
            session_id = asyncio.run(register_session())
        except Exception as e:
            logger.error(f"Failed to register session: {str(e)}")
            return jsonify({'error': f'Failed to create session: {str(e)}'}), 500
        
        # Return session details
        response_data = {
            'session_id': session_id,
            'session_type': session.session_type.value,
            'status': session.status.value,
            'form_mapping_id': session.form_mapping_id,
            'target_url': session.target_url,
            'created_at': session.created_at.isoformat(),
            'total_actions': len(session.actions),
            'configuration': session.configuration.to_dict(),
            'form_validation': session.form_data_filled.get('validation', {}) if session.form_data_filled else {},
            'completion_percentage': session.form_data_filled.get('completion_percentage', 0) if session.form_data_filled else 0
        }
        
        logger.info(f"Created automation session: {session_id}")
        return jsonify(response_data), 201
        
    except Exception as e:
        logger.error(f"Session creation error: {str(e)}")
        return handle_api_error(e)


@automation_bp.route('/sessions/<session_id>', methods=['GET'])
@require_session
def get_session(session_id):
    """Get session details and status"""
    try:
        session = automation_service.get_session(session_id)
        if not session:
            return jsonify({'error': 'Session not found'}), 404
        
        # Get current status
        status_data = automation_service.get_session_status(session_id)
        
        # Get detailed session info
        session_data = {
            'session_id': session.session_id,
            'session_type': session.session_type.value,
            'status': session.status.value,
            'form_mapping_id': session.form_mapping_id,
            'target_url': session.target_url,
            'created_at': session.created_at.isoformat(),
            'started_at': session.started_at.isoformat() if session.started_at else None,
            'completed_at': session.completed_at.isoformat() if session.completed_at else None,
            'last_activity_at': session.last_activity_at.isoformat() if session.last_activity_at else None,
            'progress_percentage': session.get_progress_percentage(),
            'current_action_index': session.current_action_index,
            'total_actions': len(session.actions),
            'metrics': session.metrics.to_dict(),
            'errors': session.error_messages,
            'configuration': session.configuration.to_dict(),
            'user_paused': session.user_paused,
            'can_continue': session.can_continue(),
            'is_expired': session.is_expired()
        }
        
        return jsonify(session_data), 200
        
    except Exception as e:
        logger.error(f"Get session error: {str(e)}")
        return handle_api_error(e)


@automation_bp.route('/sessions/<session_id>/start', methods=['POST'])
@require_session
@async_route
async def start_session(session_id):
    """Start automation session"""
    try:
        session = automation_service.get_session(session_id)
        if not session:
            return jsonify({'error': 'Session not found'}), 404
        
        if session.status != SessionStatus.PENDING:
            return jsonify({'error': f'Cannot start session in {session.status.value} state'}), 400
        
        # Start the session asynchronously
        await automation_service.start_session(session_id)
        
        return jsonify({
            'session_id': session_id,
            'status': 'started',
            'message': 'Automation session started successfully'
        }), 200
        
    except SessionNotFoundError as e:
        return jsonify({'error': str(e)}), 404
    except BrowserAutomationError as e:
        logger.error(f"Automation start error: {str(e)}")
        return jsonify({'error': f'Failed to start automation: {str(e)}'}), 500
    except Exception as e:
        logger.error(f"Start session error: {str(e)}")
        return handle_api_error(e)


@automation_bp.route('/sessions/<session_id>/pause', methods=['POST'])
@require_session
@async_route
async def pause_session(session_id):
    """Pause automation session"""
    try:
        session = automation_service.get_session(session_id)
        if not session:
            return jsonify({'error': 'Session not found'}), 404
        
        if session.status != SessionStatus.RUNNING:
            return jsonify({'error': f'Cannot pause session in {session.status.value} state'}), 400
        
        await automation_service.pause_session(session_id)
        
        return jsonify({
            'session_id': session_id,
            'status': 'paused',
            'message': 'Automation session paused successfully'
        }), 200
        
    except SessionNotFoundError as e:
        return jsonify({'error': str(e)}), 404
    except Exception as e:
        logger.error(f"Pause session error: {str(e)}")
        return handle_api_error(e)


@automation_bp.route('/sessions/<session_id>/resume', methods=['POST'])
@require_session
@async_route
async def resume_session(session_id):
    """Resume automation session"""
    try:
        session = automation_service.get_session(session_id)
        if not session:
            return jsonify({'error': 'Session not found'}), 404
        
        if session.status != SessionStatus.PAUSED:
            return jsonify({'error': f'Cannot resume session in {session.status.value} state'}), 400
        
        await automation_service.resume_session(session_id)
        
        return jsonify({
            'session_id': session_id,
            'status': 'resumed',
            'message': 'Automation session resumed successfully'
        }), 200
        
    except SessionNotFoundError as e:
        return jsonify({'error': str(e)}), 404
    except Exception as e:
        logger.error(f"Resume session error: {str(e)}")
        return handle_api_error(e)


@automation_bp.route('/sessions/<session_id>/cancel', methods=['POST'])
@require_session
@async_route
async def cancel_session(session_id):
    """Cancel automation session"""
    try:
        session = automation_service.get_session(session_id)
        if not session:
            return jsonify({'error': 'Session not found'}), 404
        
        if session.status in [SessionStatus.COMPLETED, SessionStatus.CANCELLED, SessionStatus.FAILED]:
            return jsonify({'error': f'Cannot cancel session in {session.status.value} state'}), 400
        
        await automation_service.cancel_session(session_id)
        
        return jsonify({
            'session_id': session_id,
            'status': 'cancelled',
            'message': 'Automation session cancelled successfully'
        }), 200
        
    except SessionNotFoundError as e:
        return jsonify({'error': str(e)}), 404
    except Exception as e:
        logger.error(f"Cancel session error: {str(e)}")
        return handle_api_error(e)


@automation_bp.route('/sessions', methods=['GET'])
@require_session
def list_sessions():
    """List all active automation sessions"""
    try:
        sessions = []
        
        for session_id, session in automation_service.active_sessions.items():
            session_info = {
                'session_id': session.session_id,
                'session_type': session.session_type.value,
                'status': session.status.value,
                'form_mapping_id': session.form_mapping_id,
                'target_url': session.target_url,
                'created_at': session.created_at.isoformat(),
                'started_at': session.started_at.isoformat() if session.started_at else None,
                'progress_percentage': session.get_progress_percentage(),
                'current_action_index': session.current_action_index,
                'total_actions': len(session.actions),
                'user_paused': session.user_paused,
                'last_activity_at': session.last_activity_at.isoformat() if session.last_activity_at else None
            }
            sessions.append(session_info)
        
        # Sort by created_at descending
        sessions.sort(key=lambda x: x['created_at'], reverse=True)
        
        return jsonify({
            'sessions': sessions,
            'total_count': len(sessions),
            'timestamp': datetime.now().isoformat()
        }), 200
        
    except Exception as e:
        logger.error(f"List sessions error: {str(e)}")
        return handle_api_error(e)


@automation_bp.route('/sessions/<session_id>/actions', methods=['GET'])
@require_session
def get_session_actions(session_id):
    """Get session actions and their status"""
    try:
        session = automation_service.get_session(session_id)
        if not session:
            return jsonify({'error': 'Session not found'}), 404
        
        actions_data = []
        for i, action in enumerate(session.actions):
            action_info = {
                'index': i,
                'action_id': action.action_id,
                'action_type': action.action_type.value,
                'target_field': action.target_field,
                'target_value': action.target_value,
                'description': action.description,
                'execution_order': action.execution_order,
                'is_critical': action.is_critical,
                'depends_on': action.depends_on,
                'status': action.result.status.value if action.result else 'pending',
                'success': action.result.success if action.result else None,
                'error_message': action.result.error_message if action.result else None,
                'duration_ms': action.result.duration_ms if action.result else None,
                'retry_count': action.result.retry_count if action.result else 0,
                'screenshot_path': action.result.screenshot_path if action.result else None
            }
            actions_data.append(action_info)
        
        return jsonify({
            'session_id': session_id,
            'current_action_index': session.current_action_index,
            'total_actions': len(session.actions),
            'actions': actions_data
        }), 200
        
    except Exception as e:
        logger.error(f"Get session actions error: {str(e)}")
        return handle_api_error(e)


@automation_bp.route('/sessions/<session_id>/logs', methods=['GET'])
@require_session
def get_session_logs(session_id):
    """Get session logs and activities"""
    try:
        session = automation_service.get_session(session_id)
        if not session:
            return jsonify({'error': 'Session not found'}), 404
        
        # Get query parameters for pagination
        limit = request.args.get('limit', 50, type=int)
        offset = request.args.get('offset', 0, type=int)
        level = request.args.get('level', None)  # Filter by log level
        
        # Filter logs by level if specified
        filtered_logs = session.log_entries
        if level:
            filtered_logs = [log for log in session.log_entries if log.get('level', '').upper() == level.upper()]
        
        # Apply pagination
        total_count = len(filtered_logs)
        paginated_logs = filtered_logs[offset:offset+limit]
        
        return jsonify({
            'session_id': session_id,
            'logs': paginated_logs,
            'total_count': total_count,
            'limit': limit,
            'offset': offset,
            'has_more': offset + limit < total_count
        }), 200
        
    except Exception as e:
        logger.error(f"Get session logs error: {str(e)}")
        return handle_api_error(e)


@automation_bp.route('/sessions/<session_id>/screenshots', methods=['GET'])
@require_session
def get_session_screenshots(session_id):
    """Get session screenshots"""
    try:
        session = automation_service.get_session(session_id)
        if not session:
            return jsonify({'error': 'Session not found'}), 404
        
        screenshots = []
        for screenshot_path in session.screenshots:
            screenshot_info = {
                'path': screenshot_path,
                'filename': screenshot_path.split('/')[-1],
                'url': f'/api/automation/sessions/{session_id}/screenshots/{screenshot_path.split("/")[-1]}'
            }
            screenshots.append(screenshot_info)
        
        return jsonify({
            'session_id': session_id,
            'screenshots': screenshots,
            'count': len(screenshots)
        }), 200
        
    except Exception as e:
        logger.error(f"Get session screenshots error: {str(e)}")
        return handle_api_error(e)


@automation_bp.route('/form-mappings', methods=['GET'])
@require_session
def list_form_mappings():
    """List available form mappings"""
    try:
        mappings = form_mapping_manager.list_mappings()
        
        mappings_data = []
        for mapping_id in mappings:
            mapping = form_mapping_manager.load_mapping(mapping_id)
            if mapping:
                mapping_info = {
                    'mapping_id': mapping.mapping_id,
                    'form_name': mapping.form_name,
                    'target_url_pattern': mapping.target_url_pattern,
                    'description': mapping.description,
                    'version': mapping.version,
                    'supported_browsers': mapping.supported_browsers,
                    'field_count': len(mapping.field_mappings)
                }
                mappings_data.append(mapping_info)
        
        return jsonify({
            'form_mappings': mappings_data,
            'count': len(mappings_data)
        }), 200
        
    except Exception as e:
        logger.error(f"List form mappings error: {str(e)}")
        return handle_api_error(e)


@automation_bp.route('/form-mappings/<mapping_id>', methods=['GET'])
@require_session
def get_form_mapping(mapping_id):
    """Get detailed form mapping information"""
    try:
        mapping = form_mapping_manager.load_mapping(mapping_id)
        if not mapping:
            return jsonify({'error': 'Form mapping not found'}), 404
        
        return jsonify(mapping.to_dict()), 200
        
    except Exception as e:
        logger.error(f"Get form mapping error: {str(e)}")
        return handle_api_error(e)


@automation_bp.route('/sessions/<session_id>/validate', methods=['POST'])
@require_session
def validate_session_data(session_id):
    """Validate session transaction data against form mapping"""
    try:
        session = automation_service.get_session(session_id)
        if not session:
            return jsonify({'error': 'Session not found'}), 404
        
        # Load form mapping
        form_mapping = form_mapping_manager.load_mapping(session.form_mapping_id)
        if not form_mapping:
            return jsonify({'error': 'Form mapping not found'}), 404
        
        # Create form populator and validate
        form_populator = FormPopulator(form_mapping)
        populated_fields = form_populator.populate_form(session.transaction_data)
        validation_summary = form_populator.validate_all_fields(populated_fields)
        
        # Create detailed validation response
        field_details = {}
        for field_name, populated_field in populated_fields.items():
            field_details[field_name] = {
                'original_value': populated_field.original_value,
                'formatted_value': populated_field.formatted_value,
                'validation_passed': populated_field.validation_passed,
                'validation_errors': populated_field.validation_errors,
                'transformation_applied': populated_field.transformation_applied,
                'required': populated_field.mapping_used.required
            }
        
        response_data = {
            'session_id': session_id,
            'validation_summary': validation_summary,
            'field_details': field_details,
            'completion_percentage': form_populator.get_completion_percentage(populated_fields),
            'timestamp': datetime.now().isoformat()
        }
        
        return jsonify(response_data), 200
        
    except Exception as e:
        logger.error(f"Validate session data error: {str(e)}")
        return handle_api_error(e)


@automation_bp.route('/test-connection', methods=['POST'])
@require_session
def test_browser_connection():
    """Test browser connection and form accessibility"""
    try:
        data = request.get_json()
        if not data or 'target_url' not in data:
            return jsonify({'error': 'target_url required'}), 400
        
        target_url = data['target_url']
        browser_type = data.get('browser_type', 'chrome')
        headless = data.get('headless', True)
        
        # Test browser connection asynchronously
        async def test_connection():
            from playwright.async_api import async_playwright
            
            try:
                async with async_playwright() as p:
                    if browser_type.lower() == 'firefox':
                        browser = await p.firefox.launch(headless=headless)
                    elif browser_type.lower() == 'webkit':
                        browser = await p.webkit.launch(headless=headless)
                    else:
                        browser = await p.chromium.launch(headless=headless)
                    
                    page = await browser.new_page()
                    await page.goto(target_url, timeout=30000)
                    
                    title = await page.title()
                    url = page.url
                    
                    await browser.close()
                    
                    return {
                        'success': True,
                        'title': title,
                        'final_url': url,
                        'browser_type': browser_type,
                        'accessible': True
                    }
                    
            except Exception as e:
                return {
                    'success': False,
                    'error': str(e),
                    'browser_type': browser_type,
                    'accessible': False
                }
        
        # Run test
        result = asyncio.run(test_connection())
        
        if result['success']:
            return jsonify(result), 200
        else:
            return jsonify(result), 400
            
    except Exception as e:
        logger.error(f"Test connection error: {str(e)}")
        return handle_api_error(e)


# Error handlers
@automation_bp.errorhandler(SessionNotFoundError)
def handle_session_not_found(e):
    return jsonify({'error': str(e)}), 404


@automation_bp.errorhandler(BrowserAutomationError)
def handle_automation_error(e):
    return jsonify({'error': str(e)}), 500


# Register blueprint error handlers
@automation_bp.errorhandler(404)
def not_found(e):
    return jsonify({'error': 'Endpoint not found'}), 404


@automation_bp.errorhandler(405)
def method_not_allowed(e):
    return jsonify({'error': 'Method not allowed'}), 405


@automation_bp.errorhandler(500)
def internal_error(e):
    logger.error(f"Internal server error: {str(e)}")
    return jsonify({'error': 'Internal server error'}), 500


# Initialize automation service on blueprint registration
@automation_bp.before_app_first_request
def initialize_automation_service():
    """Initialize automation service when blueprint is registered"""
    try:
        asyncio.run(automation_service.initialize())
        logger.info("Automation service initialized successfully")
    except Exception as e:
        logger.error(f"Failed to initialize automation service: {str(e)}")


if __name__ == "__main__":
    # Test the blueprint
    from flask import Flask
    
    app = Flask(__name__)
    app.register_blueprint(automation_bp)
    
    app.run(debug=True, port=5000)