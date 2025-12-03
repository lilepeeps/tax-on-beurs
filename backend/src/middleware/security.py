"""
Security middleware for Belgian Tax Form Browser Automation.

Implements comprehensive security controls including request validation,
CORS configuration, rate limiting, and security headers.
"""

import time
import hashlib
from typing import Dict, Any, Optional, List, Callable
from collections import defaultdict, deque
from datetime import datetime, timedelta
import logging
import ipaddress

from flask import Flask, request, jsonify, g
from werkzeug.exceptions import TooManyRequests, Forbidden, BadRequest
import json

logger = logging.getLogger(__name__)


class SecurityMiddleware:
    """
    Comprehensive security middleware for Flask application.
    
    Implements constitutional security requirements including:
    - Localhost-only access restriction
    - Request validation and sanitization
    - Rate limiting per endpoint and IP
    - Security headers injection
    - Request/response auditing
    """
    
    def __init__(self, app: Flask):
        """Initialize security middleware with Flask app."""
        self.app = app
        self.rate_limiters = defaultdict(lambda: defaultdict(deque))
        self.blocked_ips = set()
        self.suspicious_activity = defaultdict(int)
        
        # Configuration
        self.max_requests_per_minute = app.config.get('RATE_LIMIT_PER_MINUTE', 60)
        self.max_requests_per_hour = app.config.get('RATE_LIMIT_PER_HOUR', 1000)
        self.max_content_length = app.config.get('MAX_CONTENT_LENGTH', 10 * 1024 * 1024)  # 10MB
        self.blocked_user_agents = app.config.get('BLOCKED_USER_AGENTS', [])
        
        self._setup_middleware()
    
    def _setup_middleware(self) -> None:
        """Setup middleware handlers."""
        self.app.before_request(self._before_request)
        self.app.after_request(self._after_request)
    
    def _before_request(self) -> Optional[Any]:
        """Execute security checks before each request."""
        try:
            # Record request start time
            g.request_start_time = time.time()
            g.request_id = self._generate_request_id()
            
            # Constitutional requirement: localhost only
            if not self._is_localhost_request():
                return self._security_violation("Non-localhost access attempt", 403)
            
            # Check if IP is blocked
            if self._is_ip_blocked(request.remote_addr):
                return self._security_violation("IP address is blocked", 403)
            
            # Validate user agent
            if self._is_user_agent_blocked():
                return self._security_violation("User agent is blocked", 403)
            
            # Rate limiting
            if not self._check_rate_limits():
                return self._security_violation("Rate limit exceeded", 429)
            
            # Content length validation
            if not self._validate_content_length():
                return self._security_violation("Request payload too large", 413)
            
            # Request sanitization
            if not self._sanitize_request():
                return self._security_violation("Invalid request format", 400)
            
            # Log request
            self._log_request()
            
        except Exception as e:
            logger.error(f"Security middleware error: {e}", exc_info=True)
            return self._security_violation("Security check failed", 500)
    
    def _after_request(self, response) -> Any:
        """Execute security actions after each request."""
        try:
            # Add security headers
            self._add_security_headers(response)
            
            # Log response
            self._log_response(response)
            
            # Update rate limit tracking
            self._update_rate_limits()
            
            return response
            
        except Exception as e:
            logger.error(f"Security middleware post-processing error: {e}", exc_info=True)
            return response
    
    def _is_localhost_request(self) -> bool:
        """Check if request is from localhost (constitutional requirement)."""
        remote_addr = request.remote_addr
        
        # Handle IPv4 and IPv6 localhost
        localhost_addresses = ['127.0.0.1', '::1', 'localhost']
        
        if remote_addr in localhost_addresses:
            return True
        
        # Check if it's a localhost IPv4 range
        try:
            ip = ipaddress.ip_address(remote_addr)
            if ip.is_loopback:
                return True
        except ValueError:
            pass
        
        return False
    
    def _is_ip_blocked(self, ip: str) -> bool:
        """Check if IP address is in blocked list."""
        return ip in self.blocked_ips
    
    def _is_user_agent_blocked(self) -> bool:
        """Check if user agent is blocked."""
        user_agent = request.headers.get('User-Agent', '').lower()
        
        for blocked_agent in self.blocked_user_agents:
            if blocked_agent.lower() in user_agent:
                return True
        
        # Block empty or suspicious user agents
        if not user_agent or len(user_agent) < 3:
            return True
        
        return False
    
    def _check_rate_limits(self) -> bool:
        """Check rate limits for current request."""
        client_ip = request.remote_addr
        endpoint = request.endpoint or 'unknown'
        current_time = time.time()
        
        # Per-minute rate limiting
        minute_window = self.rate_limiters[client_ip][f"{endpoint}_minute"]
        minute_cutoff = current_time - 60
        
        # Remove old entries
        while minute_window and minute_window[0] < minute_cutoff:
            minute_window.popleft()
        
        if len(minute_window) >= self.max_requests_per_minute:
            logger.warning(f"Rate limit exceeded for {client_ip}: {len(minute_window)} requests/minute")
            return False
        
        # Per-hour rate limiting
        hour_window = self.rate_limiters[client_ip][f"{endpoint}_hour"]
        hour_cutoff = current_time - 3600
        
        # Remove old entries
        while hour_window and hour_window[0] < hour_cutoff:
            hour_window.popleft()
        
        if len(hour_window) >= self.max_requests_per_hour:
            logger.warning(f"Hourly rate limit exceeded for {client_ip}: {len(hour_window)} requests/hour")
            return False
        
        return True
    
    def _validate_content_length(self) -> bool:
        """Validate request content length."""
        content_length = request.content_length
        
        if content_length and content_length > self.max_content_length:
            logger.warning(f"Request payload too large: {content_length} bytes")
            return False
        
        return True
    
    def _sanitize_request(self) -> bool:
        """Sanitize and validate request data."""
        try:
            # Validate JSON payloads
            if request.is_json:
                try:
                    json_data = request.get_json(force=True)
                    if not self._validate_json_structure(json_data):
                        return False
                except Exception as e:
                    logger.warning(f"Invalid JSON in request: {e}")
                    return False
            
            # Validate query parameters
            if not self._validate_query_params():
                return False
            
            # Check for suspicious patterns
            if self._detect_suspicious_patterns():
                return False
            
            return True
            
        except Exception as e:
            logger.error(f"Request sanitization error: {e}")
            return False
    
    def _validate_json_structure(self, data: Any) -> bool:
        """Validate JSON data structure and content."""
        if data is None:
            return True
        
        # Prevent deeply nested objects (DoS protection)
        if not self._check_json_depth(data, max_depth=10):
            logger.warning("JSON payload exceeds maximum nesting depth")
            return False
        
        # Check for excessively large strings
        if not self._check_string_lengths(data, max_length=10000):
            logger.warning("JSON contains excessively long strings")
            return False
        
        return True
    
    def _check_json_depth(self, obj: Any, current_depth: int = 0, max_depth: int = 10) -> bool:
        """Check JSON object nesting depth."""
        if current_depth > max_depth:
            return False
        
        if isinstance(obj, dict):
            for value in obj.values():
                if not self._check_json_depth(value, current_depth + 1, max_depth):
                    return False
        elif isinstance(obj, list):
            for item in obj:
                if not self._check_json_depth(item, current_depth + 1, max_depth):
                    return False
        
        return True
    
    def _check_string_lengths(self, obj: Any, max_length: int = 10000) -> bool:
        """Check for excessively long strings in JSON."""
        if isinstance(obj, str) and len(obj) > max_length:
            return False
        elif isinstance(obj, dict):
            for key, value in obj.items():
                if len(str(key)) > max_length:
                    return False
                if not self._check_string_lengths(value, max_length):
                    return False
        elif isinstance(obj, list):
            for item in obj:
                if not self._check_string_lengths(item, max_length):
                    return False
        
        return True
    
    def _validate_query_params(self) -> bool:
        """Validate query parameters for suspicious content."""
        for key, value in request.args.items():
            # Check parameter name length
            if len(key) > 100:
                logger.warning(f"Query parameter name too long: {key}")
                return False
            
            # Check parameter value length
            if len(value) > 1000:
                logger.warning(f"Query parameter value too long: {key}={value}")
                return False
            
            # Check for SQL injection patterns
            if self._contains_sql_injection(value):
                logger.warning(f"Potential SQL injection in parameter: {key}={value}")
                return False
        
        return True
    
    def _contains_sql_injection(self, value: str) -> bool:
        """Check for common SQL injection patterns."""
        sql_patterns = [
            "union", "select", "insert", "update", "delete", "drop",
            "exec", "execute", "sp_", "xp_", "script", "javascript",
            "vbscript", "onload", "onerror", "onclick"
        ]
        
        value_lower = value.lower()
        for pattern in sql_patterns:
            if pattern in value_lower:
                return True
        
        return False
    
    def _detect_suspicious_patterns(self) -> bool:
        """Detect suspicious request patterns."""
        # Check for directory traversal
        if any(pattern in request.path for pattern in ["../", "..\\", "%2e%2e"]):
            logger.warning(f"Directory traversal attempt: {request.path}")
            return True
        
        # Check for file inclusion attempts
        if any(pattern in request.full_path for pattern in ["/etc/passwd", "/proc/", "windows/system32"]):
            logger.warning(f"File inclusion attempt: {request.full_path}")
            return True
        
        return False
    
    def _add_security_headers(self, response) -> None:
        """Add security headers to response."""
        # Constitutional compliance headers
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['X-Frame-Options'] = 'DENY'
        response.headers['X-XSS-Protection'] = '1; mode=block'
        response.headers['Strict-Transport-Security'] = 'max-age=31536000; includeSubDomains'
        response.headers['Referrer-Policy'] = 'strict-origin-when-cross-origin'
        response.headers['Permissions-Policy'] = 'geolocation=(), microphone=(), camera=()'
        
        # Content Security Policy for localhost only
        response.headers['Content-Security-Policy'] = (
            "default-src 'self' http://localhost:* http://127.0.0.1:*; "
            "script-src 'self' 'unsafe-inline' http://localhost:* http://127.0.0.1:*; "
            "style-src 'self' 'unsafe-inline' http://localhost:* http://127.0.0.1:*; "
            "connect-src 'self' http://localhost:* http://127.0.0.1:*"
        )
        
        # Add request ID to response
        if hasattr(g, 'request_id'):
            response.headers['X-Request-ID'] = g.request_id
    
    def _update_rate_limits(self) -> None:
        """Update rate limit tracking for current request."""
        client_ip = request.remote_addr
        endpoint = request.endpoint or 'unknown'
        current_time = time.time()
        
        # Add to rate limit windows
        self.rate_limiters[client_ip][f"{endpoint}_minute"].append(current_time)
        self.rate_limiters[client_ip][f"{endpoint}_hour"].append(current_time)
    
    def _generate_request_id(self) -> str:
        """Generate unique request ID."""
        timestamp = str(time.time())
        remote_addr = request.remote_addr or 'unknown'
        user_agent = request.headers.get('User-Agent', 'unknown')
        
        content = f"{timestamp}:{remote_addr}:{user_agent}"
        return hashlib.md5(content.encode()).hexdigest()[:16]
    
    def _log_request(self) -> None:
        """Log incoming request for audit trail."""
        logger.info(f"Request {g.request_id}: {request.method} {request.path} "
                   f"from {request.remote_addr}")
    
    def _log_response(self, response) -> None:
        """Log outgoing response for audit trail."""
        duration = time.time() - g.request_start_time
        logger.info(f"Response {g.request_id}: {response.status_code} "
                   f"({duration:.3f}s)")
    
    def _security_violation(self, reason: str, status_code: int) -> Any:
        """Handle security violation."""
        client_ip = request.remote_addr
        
        logger.warning(f"Security violation from {client_ip}: {reason}")
        
        # Track suspicious activity
        self.suspicious_activity[client_ip] += 1
        
        # Block IP after multiple violations
        if self.suspicious_activity[client_ip] >= 10:
            self.blocked_ips.add(client_ip)
            logger.error(f"IP {client_ip} blocked after repeated violations")
        
        return jsonify({
            "error": {
                "code": status_code,
                "message": "Security check failed",
                "request_id": getattr(g, 'request_id', 'unknown')
            }
        }), status_code
    
    def block_ip(self, ip: str) -> None:
        """Manually block an IP address."""
        self.blocked_ips.add(ip)
        logger.warning(f"IP {ip} manually blocked")
    
    def unblock_ip(self, ip: str) -> None:
        """Manually unblock an IP address."""
        self.blocked_ips.discard(ip)
        self.suspicious_activity.pop(ip, None)
        logger.info(f"IP {ip} unblocked")
    
    def get_security_status(self) -> Dict[str, Any]:
        """Get current security status and statistics."""
        return {
            "blocked_ips": list(self.blocked_ips),
            "suspicious_activity_count": len(self.suspicious_activity),
            "rate_limiter_stats": {
                "tracked_ips": len(self.rate_limiters),
                "total_windows": sum(len(windows) for windows in self.rate_limiters.values())
            }
        }


def setup_cors(app: Flask) -> None:
    """
    Setup CORS configuration for localhost only (constitutional requirement).
    """
    @app.after_request
    def apply_cors(response):
        """Apply CORS headers for localhost access only."""
        origin = request.headers.get('Origin')
        
        # Allow localhost origins only
        if origin and any(localhost in origin for localhost in ['localhost', '127.0.0.1']):
            response.headers['Access-Control-Allow-Origin'] = origin
            response.headers['Access-Control-Allow-Methods'] = 'GET, POST, PUT, DELETE, OPTIONS'
            response.headers['Access-Control-Allow-Headers'] = (
                'Content-Type, Authorization, X-Requested-With, X-Request-ID'
            )
            response.headers['Access-Control-Allow-Credentials'] = 'true'
            response.headers['Access-Control-Max-Age'] = '3600'
        
        return response


def setup_rate_limiting(app: Flask) -> None:
    """Setup rate limiting configuration."""
    # Rate limiting is handled by SecurityMiddleware
    # This function exists for explicit setup if needed
    pass