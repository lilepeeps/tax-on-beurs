"""
Session management middleware for Flask application.
Implements secure session handling, validation, and cleanup.
"""

import time
import secrets
import hashlib
from datetime import datetime, timedelta
from typing import Dict, Any, Optional
from collections import defaultdict

from flask import Flask, request, session, g, current_app, jsonify
from werkzeug.security import generate_password_hash, check_password_hash


class SessionManagement:
    """Session management middleware for secure session handling."""
    
    def __init__(self, app=None):
        self.app = app
        self.active_sessions = {}  # In-memory session store
        self.session_timeouts = defaultdict(float)
        
        if app:
            self.init_app(app)
    
    def init_app(self, app):
        """Initialize session management with Flask app."""
        self.app = app
        
        # Configure session settings
        app.config.setdefault('SESSION_TIMEOUT', 3600)  # 1 hour
        app.config.setdefault('SESSION_REFRESH_THRESHOLD', 300)  # 5 minutes
        app.config.setdefault('MAX_CONCURRENT_SESSIONS', 5)
        app.config.setdefault('SESSION_COOKIE_SECURE', True)
        app.config.setdefault('SESSION_COOKIE_HTTPONLY', True)
        app.config.setdefault('SESSION_COOKIE_SAMESITE', 'Strict')
        
        # Register middleware functions
        app.before_request(self.before_request)
        app.after_request(self.after_request)
        
        # Setup session cleanup
        app.teardown_appcontext(self.cleanup_expired_sessions)
        
        app.logger.info("Session management middleware initialized")
    
    def before_request(self):
        """Process session before each request."""
        # Skip session validation for health endpoints
        if request.endpoint and 'health' in request.endpoint:
            return
        
        # Initialize session context
        g.session_valid = False
        g.session_id = None
        g.user_session = None
        
        # Get or create session ID
        session_id = self._get_or_create_session_id()
        
        # Validate session
        if session_id:
            if self._validate_session(session_id):
                g.session_valid = True
                g.session_id = session_id
                g.user_session = self.active_sessions.get(session_id)
                
                # Update session activity
                self._update_session_activity(session_id)
            else:
                # Invalid session - clean up
                self._cleanup_invalid_session(session_id)
                return self._create_new_session_response()
    
    def after_request(self, response):
        """Process session after each request."""
        # Update session cookie if needed
        if g.get('session_id'):
            self._update_session_cookie(response)
        
        return response
    
    def cleanup_expired_sessions(self, error=None):
        """Clean up expired sessions."""
        current_time = time.time()
        session_timeout = current_app.config['SESSION_TIMEOUT']
        
        expired_sessions = []
        for session_id, session_data in list(self.active_sessions.items()):
            if current_time - session_data.get('last_activity', 0) > session_timeout:
                expired_sessions.append(session_id)
        
        for session_id in expired_sessions:
            self._remove_session(session_id)
            current_app.logger.debug(f"Expired session removed: {session_id}")
    
    def _get_or_create_session_id(self):
        """Get existing session ID or create new one."""
        # Try to get from cookie first
        session_id = request.cookies.get('session_id')
        
        if not session_id:
            # Try to get from session storage
            session_id = session.get('session_id')
        
        if not session_id:
            # Create new session
            session_id = self._create_new_session()
        
        return session_id
    
    def _validate_session(self, session_id):
        """Validate session ID and check if session is active."""
        if not session_id:
            return False
        
        # Check if session exists in memory
        if session_id not in self.active_sessions:
            return False
        
        session_data = self.active_sessions[session_id]
        current_time = time.time()
        
        # Check if session has expired
        session_timeout = current_app.config['SESSION_TIMEOUT']
        if current_time - session_data.get('last_activity', 0) > session_timeout:
            return False
        
        # Validate session fingerprint
        if not self._validate_session_fingerprint(session_data):
            return False
        
        return True
    
    def _validate_session_fingerprint(self, session_data):
        """Validate session fingerprint for security."""
        current_fingerprint = self._generate_session_fingerprint()
        stored_fingerprint = session_data.get('fingerprint')
        
        return current_fingerprint == stored_fingerprint
    
    def _generate_session_fingerprint(self):
        """Generate session fingerprint based on request characteristics."""
        user_agent = request.headers.get('User-Agent', '')
        remote_addr = request.remote_addr or ''
        accept_language = request.headers.get('Accept-Language', '')
        
        fingerprint_data = f"{user_agent}:{remote_addr}:{accept_language}"
        return hashlib.sha256(fingerprint_data.encode()).hexdigest()
    
    def _create_new_session(self):
        """Create new session with security measures."""
        # Generate secure session ID
        session_id = secrets.token_urlsafe(32)
        
        # Check for duplicate session IDs (extremely unlikely but safe)
        while session_id in self.active_sessions:
            session_id = secrets.token_urlsafe(32)
        
        # Create session data
        current_time = time.time()
        session_data = {
            'session_id': session_id,
            'created_at': current_time,
            'last_activity': current_time,
            'fingerprint': self._generate_session_fingerprint(),
            'ip_address': request.remote_addr,
            'user_agent': request.headers.get('User-Agent', ''),
            'csrf_token': secrets.token_urlsafe(32),
            'data': {}  # User session data
        }
        
        # Enforce session limits
        self._enforce_session_limits()
        
        # Store session
        self.active_sessions[session_id] = session_data
        session['session_id'] = session_id
        
        current_app.logger.info(f"New session created: {session_id[:8]}...")
        return session_id
    
    def _enforce_session_limits(self):
        """Enforce maximum concurrent sessions per IP."""
        max_sessions = current_app.config['MAX_CONCURRENT_SESSIONS']
        current_ip = request.remote_addr
        
        # Count sessions for current IP
        ip_sessions = [
            sid for sid, data in self.active_sessions.items()
            if data.get('ip_address') == current_ip
        ]
        
        # Remove oldest sessions if limit exceeded
        if len(ip_sessions) >= max_sessions:
            sessions_by_age = sorted(
                ip_sessions,
                key=lambda sid: self.active_sessions[sid]['last_activity']
            )
            
            # Remove oldest sessions
            for session_id in sessions_by_age[:-max_sessions + 1]:
                self._remove_session(session_id)
                current_app.logger.warning(f"Session limit exceeded, removed session: {session_id[:8]}...")
    
    def _update_session_activity(self, session_id):
        """Update session last activity time."""
        if session_id in self.active_sessions:
            current_time = time.time()
            self.active_sessions[session_id]['last_activity'] = current_time
            
            # Refresh session fingerprint periodically
            refresh_threshold = current_app.config['SESSION_REFRESH_THRESHOLD']
            if current_time - self.active_sessions[session_id].get('fingerprint_updated', 0) > refresh_threshold:
                self.active_sessions[session_id]['fingerprint'] = self._generate_session_fingerprint()
                self.active_sessions[session_id]['fingerprint_updated'] = current_time
    
    def _cleanup_invalid_session(self, session_id):
        """Clean up invalid or expired session."""
        if session_id in self.active_sessions:
            self._remove_session(session_id)
        
        # Clear session data
        session.pop('session_id', None)
        
        current_app.logger.warning(f"Invalid session cleaned up: {session_id[:8]}...")
    
    def _remove_session(self, session_id):
        """Remove session from active sessions."""
        self.active_sessions.pop(session_id, None)
        self.session_timeouts.pop(session_id, None)
    
    def _create_new_session_response(self):
        """Create response for new session creation."""
        new_session_id = self._create_new_session()
        
        return jsonify({
            'message': 'New session created',
            'session_id': new_session_id,
            'csrf_token': self.active_sessions[new_session_id]['csrf_token']
        }), 201
    
    def _update_session_cookie(self, response):
        """Update session cookie in response."""
        session_id = g.get('session_id')
        if not session_id:
            return
        
        # Set secure cookie options
        response.set_cookie(
            'session_id',
            session_id,
            max_age=current_app.config['SESSION_TIMEOUT'],
            secure=current_app.config['SESSION_COOKIE_SECURE'],
            httponly=current_app.config['SESSION_COOKIE_HTTPONLY'],
            samesite=current_app.config['SESSION_COOKIE_SAMESITE']
        )
    
    def get_session_data(self, key=None):
        """Get data from current session."""
        if not g.get('session_valid') or not g.get('session_id'):
            return None
        
        session_data = self.active_sessions.get(g.session_id, {}).get('data', {})
        
        if key:
            return session_data.get(key)
        return session_data
    
    def set_session_data(self, key, value):
        """Set data in current session."""
        if not g.get('session_valid') or not g.get('session_id'):
            return False
        
        session_id = g.session_id
        if session_id not in self.active_sessions:
            return False
        
        if 'data' not in self.active_sessions[session_id]:
            self.active_sessions[session_id]['data'] = {}
        
        self.active_sessions[session_id]['data'][key] = value
        return True
    
    def get_csrf_token(self):
        """Get CSRF token for current session."""
        if not g.get('session_valid') or not g.get('session_id'):
            return None
        
        return self.active_sessions.get(g.session_id, {}).get('csrf_token')
    
    def invalidate_session(self, session_id=None):
        """Invalidate current or specified session."""
        target_session = session_id or g.get('session_id')
        
        if target_session:
            self._remove_session(target_session)
            current_app.logger.info(f"Session invalidated: {target_session[:8]}...")
            return True
        
        return False
    
    def get_session_info(self):
        """Get information about current session."""
        if not g.get('session_valid') or not g.get('session_id'):
            return None
        
        session_data = self.active_sessions.get(g.session_id)
        if not session_data:
            return None
        
        return {
            'session_id': session_data['session_id'][:8] + '...',  # Truncated for security
            'created_at': datetime.fromtimestamp(session_data['created_at']).isoformat(),
            'last_activity': datetime.fromtimestamp(session_data['last_activity']).isoformat(),
            'ip_address': session_data.get('ip_address'),
            'user_agent': session_data.get('user_agent', '')[:100] + '...' if len(session_data.get('user_agent', '')) > 100 else session_data.get('user_agent', ''),
            'expires_at': datetime.fromtimestamp(
                session_data['last_activity'] + current_app.config['SESSION_TIMEOUT']
            ).isoformat()
        }
    
    def get_all_sessions(self):
        """Get information about all active sessions (for admin/debugging)."""
        sessions_info = []
        
        for session_id, session_data in self.active_sessions.items():
            sessions_info.append({
                'session_id': session_id[:8] + '...',
                'created_at': datetime.fromtimestamp(session_data['created_at']).isoformat(),
                'last_activity': datetime.fromtimestamp(session_data['last_activity']).isoformat(),
                'ip_address': session_data.get('ip_address'),
                'expires_at': datetime.fromtimestamp(
                    session_data['last_activity'] + current_app.config['SESSION_TIMEOUT']
                ).isoformat()
            })
        
        return {
            'total_sessions': len(sessions_info),
            'sessions': sessions_info
        }