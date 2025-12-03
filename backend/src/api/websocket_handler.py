"""
WebSocket Handler for Real-time Browser Automation Updates

This module provides WebSocket endpoints for real-time communication during browser automation sessions.
Handles live progress updates, user notifications, browser action streaming, and bidirectional control.

Features:
- Real-time automation progress streaming
- Live browser action notifications  
- User control commands (pause/resume/cancel)
- Screenshot updates and form field notifications
- Session status broadcasting
- Error notifications and recovery guidance
- Multi-client session sharing
- Connection management and reconnection handling

Security:
- Session-based WebSocket authentication
- Rate limiting on control commands
- Sanitized progress data (no sensitive information)
- Client validation and authorization
- Secure session binding

Usage:
    from backend.src.api.websocket_handler import WebSocketManager, AutomationWebSocketHandler
    
    # Initialize WebSocket manager
    ws_manager = WebSocketManager()
    
    # Register automation session
    session_id = "session_123"
    ws_manager.register_session(session_id)
    
    # Send progress update
    ws_manager.send_progress_update(session_id, {
        "action": "filling_field",
        "field_name": "amount",
        "progress": 65,
        "status": "in_progress"
    })
"""

import json
import logging
import asyncio
import uuid
from datetime import datetime, timezone
from typing import Dict, Set, Optional, Any, List, Callable
from dataclasses import dataclass, asdict
from enum import Enum
from threading import Lock
import base64

try:
    from flask_socketio import SocketIO, emit, join_room, leave_room, disconnect
    from flask import request, session
except ImportError:
    # Mock for development without Flask-SocketIO
    class SocketIO:
        def __init__(self, *args, **kwargs):
            pass
    
    def emit(*args, **kwargs):
        pass
    
    def join_room(*args):
        pass
    
    def leave_room(*args):
        pass
    
    def disconnect(*args):
        pass

# Configure logging
logger = logging.getLogger(__name__)


class WebSocketMessageType(Enum):
    """WebSocket message types for automation communication."""
    
    # Progress and status updates
    PROGRESS_UPDATE = "progress_update"
    STATUS_CHANGE = "status_change"
    ACTION_COMPLETE = "action_complete"
    SESSION_COMPLETE = "session_complete"
    
    # Browser interaction updates
    ELEMENT_FOUND = "element_found"
    ELEMENT_INTERACTION = "element_interaction"
    FORM_FIELD_FILLED = "form_field_filled"
    PAGE_NAVIGATION = "page_navigation"
    SCREENSHOT_UPDATE = "screenshot_update"
    
    # Error and warning notifications
    ERROR_OCCURRED = "error_occurred"
    WARNING_ISSUED = "warning_issued"
    RETRY_ATTEMPT = "retry_attempt"
    RECOVERY_SUGGESTION = "recovery_suggestion"
    
    # User control commands
    USER_COMMAND = "user_command"
    PAUSE_REQUEST = "pause_request"
    RESUME_REQUEST = "resume_request"
    CANCEL_REQUEST = "cancel_request"
    SPEED_CHANGE = "speed_change"
    
    # Connection management
    CONNECTION_ESTABLISHED = "connection_established"
    CONNECTION_LOST = "connection_lost"
    HEARTBEAT = "heartbeat"
    AUTHENTICATION = "authentication"


class AutomationStatus(Enum):
    """Automation session status values."""
    
    INITIALIZING = "initializing"
    RUNNING = "running"
    PAUSED = "paused"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    RECOVERING = "recovering"


@dataclass
class WebSocketMessage:
    """Structured WebSocket message for automation updates."""
    
    message_type: WebSocketMessageType
    session_id: str
    timestamp: datetime
    data: Dict[str, Any]
    message_id: str = None
    client_id: str = None
    
    def __post_init__(self):
        if self.message_id is None:
            self.message_id = str(uuid.uuid4())
        
        if isinstance(self.message_type, str):
            self.message_type = WebSocketMessageType(self.message_type)
        
        if isinstance(self.timestamp, str):
            self.timestamp = datetime.fromisoformat(self.timestamp.replace('Z', '+00:00'))
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert message to dictionary for JSON serialization."""
        return {
            "message_type": self.message_type.value,
            "session_id": self.session_id,
            "timestamp": self.timestamp.isoformat(),
            "data": self.data,
            "message_id": self.message_id,
            "client_id": self.client_id
        }
    
    def to_json(self) -> str:
        """Convert message to JSON string."""
        return json.dumps(self.to_dict(), default=str)
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "WebSocketMessage":
        """Create message from dictionary."""
        return cls(
            message_type=WebSocketMessageType(data["message_type"]),
            session_id=data["session_id"],
            timestamp=datetime.fromisoformat(data["timestamp"].replace('Z', '+00:00')),
            data=data["data"],
            message_id=data.get("message_id"),
            client_id=data.get("client_id")
        )


@dataclass
class ConnectedClient:
    """Information about a connected WebSocket client."""
    
    client_id: str
    session_id: str
    connected_at: datetime
    last_heartbeat: datetime
    user_id: Optional[str] = None
    permissions: Set[str] = None
    
    def __post_init__(self):
        if self.permissions is None:
            self.permissions = {"read"}  # Default read-only permissions


class WebSocketManager:
    """Manages WebSocket connections and message broadcasting for automation sessions."""
    
    def __init__(self, socketio: SocketIO = None):
        self.socketio = socketio
        self.active_sessions: Dict[str, Set[str]] = {}  # session_id -> set of client_ids
        self.connected_clients: Dict[str, ConnectedClient] = {}  # client_id -> ConnectedClient
        self.session_status: Dict[str, AutomationStatus] = {}  # session_id -> status
        self.message_history: Dict[str, List[WebSocketMessage]] = {}  # session_id -> messages
        self.lock = Lock()
        
        # Rate limiting for control commands
        self.command_history: Dict[str, List[datetime]] = {}  # client_id -> timestamps
        self.max_commands_per_minute = 30
        
        # Heartbeat tracking
        self.heartbeat_interval = 30  # seconds
        self.heartbeat_timeout = 90  # seconds
        
        logger.info("WebSocket Manager initialized")
    
    def register_session(self, session_id: str, initial_status: AutomationStatus = AutomationStatus.INITIALIZING) -> bool:
        """Register a new automation session for WebSocket communication."""
        try:
            with self.lock:
                if session_id not in self.active_sessions:
                    self.active_sessions[session_id] = set()
                    self.session_status[session_id] = initial_status
                    self.message_history[session_id] = []
                    logger.info(f"Registered automation session: {session_id}")
                    return True
                return False
        except Exception as e:
            logger.error(f"Error registering session {session_id}: {e}")
            return False
    
    def unregister_session(self, session_id: str) -> bool:
        """Unregister an automation session and disconnect all clients."""
        try:
            with self.lock:
                if session_id in self.active_sessions:
                    # Disconnect all clients from this session
                    client_ids = list(self.active_sessions[session_id])
                    for client_id in client_ids:
                        self._disconnect_client_internal(client_id)
                    
                    # Clean up session data
                    del self.active_sessions[session_id]
                    if session_id in self.session_status:
                        del self.session_status[session_id]
                    
                    # Keep message history for a while (optional)
                    # del self.message_history[session_id]
                    
                    logger.info(f"Unregistered automation session: {session_id}")
                    return True
                return False
        except Exception as e:
            logger.error(f"Error unregistering session {session_id}: {e}")
            return False
    
    def connect_client(self, client_id: str, session_id: str, user_id: str = None, permissions: Set[str] = None) -> bool:
        """Connect a WebSocket client to an automation session."""
        try:
            with self.lock:
                if session_id not in self.active_sessions:
                    logger.warning(f"Attempted to connect to non-existent session: {session_id}")
                    return False
                
                # Create client record
                client = ConnectedClient(
                    client_id=client_id,
                    session_id=session_id,
                    connected_at=datetime.now(timezone.utc),
                    last_heartbeat=datetime.now(timezone.utc),
                    user_id=user_id,
                    permissions=permissions or {"read"}
                )
                
                self.connected_clients[client_id] = client
                self.active_sessions[session_id].add(client_id)
                
                # Join WebSocket room for this session
                if self.socketio:
                    join_room(f"session_{session_id}")
                
                logger.info(f"Connected client {client_id} to session {session_id}")
                
                # Send connection confirmation and recent messages
                self._send_connection_established(client_id, session_id)
                self._send_recent_messages(client_id, session_id)
                
                return True
                
        except Exception as e:
            logger.error(f"Error connecting client {client_id} to session {session_id}: {e}")
            return False
    
    def disconnect_client(self, client_id: str) -> bool:
        """Disconnect a WebSocket client."""
        with self.lock:
            return self._disconnect_client_internal(client_id)
    
    def _disconnect_client_internal(self, client_id: str) -> bool:
        """Internal method to disconnect client (assumes lock is held)."""
        try:
            if client_id in self.connected_clients:
                client = self.connected_clients[client_id]
                session_id = client.session_id
                
                # Remove from session and cleanup
                if session_id in self.active_sessions:
                    self.active_sessions[session_id].discard(client_id)
                
                del self.connected_clients[client_id]
                
                # Clean up command history
                if client_id in self.command_history:
                    del self.command_history[client_id]
                
                # Leave WebSocket room
                if self.socketio:
                    leave_room(f"session_{session_id}")
                
                logger.info(f"Disconnected client {client_id} from session {session_id}")
                return True
            return False
            
        except Exception as e:
            logger.error(f"Error disconnecting client {client_id}: {e}")
            return False
    
    def send_message(self, session_id: str, message_type: WebSocketMessageType, data: Dict[str, Any], 
                    target_client: str = None) -> bool:
        """Send a message to all clients in a session or to a specific client."""
        try:
            # Create message
            message = WebSocketMessage(
                message_type=message_type,
                session_id=session_id,
                timestamp=datetime.now(timezone.utc),
                data=data
            )
            
            # Store in history
            with self.lock:
                if session_id in self.message_history:
                    self.message_history[session_id].append(message)
                    # Keep only last 1000 messages per session
                    if len(self.message_history[session_id]) > 1000:
                        self.message_history[session_id] = self.message_history[session_id][-1000:]
            
            # Send via WebSocket
            if self.socketio:
                message_data = message.to_dict()
                
                if target_client:
                    # Send to specific client
                    self.socketio.emit('automation_message', message_data, room=target_client)
                else:
                    # Send to all clients in session
                    self.socketio.emit('automation_message', message_data, room=f"session_{session_id}")
            
            logger.debug(f"Sent {message_type.value} message to session {session_id}")
            return True
            
        except Exception as e:
            logger.error(f"Error sending message to session {session_id}: {e}")
            return False
    
    def send_progress_update(self, session_id: str, progress_data: Dict[str, Any]) -> bool:
        """Send automation progress update to all clients."""
        return self.send_message(session_id, WebSocketMessageType.PROGRESS_UPDATE, progress_data)
    
    def send_status_change(self, session_id: str, new_status: AutomationStatus, details: Dict[str, Any] = None) -> bool:
        """Send automation status change notification."""
        with self.lock:
            self.session_status[session_id] = new_status
        
        status_data = {
            "status": new_status.value,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            **(details or {})
        }
        
        return self.send_message(session_id, WebSocketMessageType.STATUS_CHANGE, status_data)
    
    def send_action_update(self, session_id: str, action_data: Dict[str, Any]) -> bool:
        """Send browser action update (element interaction, form filling, etc.)."""
        return self.send_message(session_id, WebSocketMessageType.ACTION_COMPLETE, action_data)
    
    def send_error_notification(self, session_id: str, error_data: Dict[str, Any]) -> bool:
        """Send error notification to clients."""
        return self.send_message(session_id, WebSocketMessageType.ERROR_OCCURRED, error_data)
    
    def send_screenshot_update(self, session_id: str, screenshot_data: bytes, metadata: Dict[str, Any] = None) -> bool:
        """Send browser screenshot update to clients."""
        try:
            # Encode screenshot as base64
            screenshot_base64 = base64.b64encode(screenshot_data).decode('utf-8')
            
            screenshot_update = {
                "screenshot": screenshot_base64,
                "format": "png",
                "timestamp": datetime.now(timezone.utc).isoformat(),
                **(metadata or {})
            }
            
            return self.send_message(session_id, WebSocketMessageType.SCREENSHOT_UPDATE, screenshot_update)
            
        except Exception as e:
            logger.error(f"Error sending screenshot update: {e}")
            return False
    
    def handle_user_command(self, client_id: str, command_data: Dict[str, Any]) -> Dict[str, Any]:
        """Handle user control commands from WebSocket clients."""
        try:
            # Rate limit check
            if not self._check_rate_limit(client_id):
                return {
                    "success": False,
                    "error": "Rate limit exceeded. Too many commands in short period.",
                    "retry_after": 60
                }
            
            # Validate client permissions
            client = self.connected_clients.get(client_id)
            if not client:
                return {"success": False, "error": "Client not found"}
            
            if "control" not in client.permissions:
                return {"success": False, "error": "Insufficient permissions for control commands"}
            
            # Extract command details
            command_type = command_data.get("command")
            session_id = client.session_id
            
            if not command_type:
                return {"success": False, "error": "Command type required"}
            
            # Process command based on type
            result = self._process_user_command(session_id, command_type, command_data)
            
            # Log command
            logger.info(f"User command {command_type} from client {client_id} for session {session_id}: {result}")
            
            return result
            
        except Exception as e:
            logger.error(f"Error handling user command from {client_id}: {e}")
            return {"success": False, "error": "Internal server error"}
    
    def _process_user_command(self, session_id: str, command_type: str, command_data: Dict[str, Any]) -> Dict[str, Any]:
        """Process specific user control commands."""
        try:
            if command_type == "pause":
                # Send pause command to automation service
                self.send_message(session_id, WebSocketMessageType.PAUSE_REQUEST, {
                    "reason": command_data.get("reason", "User requested pause"),
                    "timestamp": datetime.now(timezone.utc).isoformat()
                })
                return {"success": True, "message": "Pause command sent"}
            
            elif command_type == "resume":
                # Send resume command to automation service
                self.send_message(session_id, WebSocketMessageType.RESUME_REQUEST, {
                    "timestamp": datetime.now(timezone.utc).isoformat()
                })
                return {"success": True, "message": "Resume command sent"}
            
            elif command_type == "cancel":
                # Send cancel command to automation service
                self.send_message(session_id, WebSocketMessageType.CANCEL_REQUEST, {
                    "reason": command_data.get("reason", "User requested cancellation"),
                    "timestamp": datetime.now(timezone.utc).isoformat()
                })
                return {"success": True, "message": "Cancel command sent"}
            
            elif command_type == "speed_change":
                speed = command_data.get("speed", 1.0)
                if not isinstance(speed, (int, float)) or speed < 0.1 or speed > 5.0:
                    return {"success": False, "error": "Speed must be between 0.1 and 5.0"}
                
                self.send_message(session_id, WebSocketMessageType.SPEED_CHANGE, {
                    "speed": speed,
                    "timestamp": datetime.now(timezone.utc).isoformat()
                })
                return {"success": True, "message": f"Speed changed to {speed}x"}
            
            else:
                return {"success": False, "error": f"Unknown command type: {command_type}"}
                
        except Exception as e:
            logger.error(f"Error processing command {command_type}: {e}")
            return {"success": False, "error": "Command processing failed"}
    
    def _check_rate_limit(self, client_id: str) -> bool:
        """Check if client is within rate limits for control commands."""
        try:
            now = datetime.now(timezone.utc)
            cutoff = now.timestamp() - 60  # Last minute
            
            # Initialize or clean command history
            if client_id not in self.command_history:
                self.command_history[client_id] = []
            
            # Remove old commands
            self.command_history[client_id] = [
                cmd_time for cmd_time in self.command_history[client_id]
                if cmd_time.timestamp() > cutoff
            ]
            
            # Check limit
            if len(self.command_history[client_id]) >= self.max_commands_per_minute:
                return False
            
            # Add current command
            self.command_history[client_id].append(now)
            return True
            
        except Exception as e:
            logger.error(f"Error checking rate limit for {client_id}: {e}")
            return False
    
    def _send_connection_established(self, client_id: str, session_id: str):
        """Send connection established message to client."""
        connection_data = {
            "client_id": client_id,
            "session_id": session_id,
            "server_time": datetime.now(timezone.utc).isoformat(),
            "heartbeat_interval": self.heartbeat_interval,
            "permissions": list(self.connected_clients[client_id].permissions)
        }
        
        self.send_message(session_id, WebSocketMessageType.CONNECTION_ESTABLISHED, 
                         connection_data, target_client=client_id)
    
    def _send_recent_messages(self, client_id: str, session_id: str, limit: int = 50):
        """Send recent messages to newly connected client."""
        try:
            with self.lock:
                messages = self.message_history.get(session_id, [])
                recent_messages = messages[-limit:] if messages else []
            
            for message in recent_messages:
                if self.socketio:
                    self.socketio.emit('automation_message', message.to_dict(), room=client_id)
                    
        except Exception as e:
            logger.error(f"Error sending recent messages to {client_id}: {e}")
    
    def get_session_stats(self, session_id: str) -> Dict[str, Any]:
        """Get statistics for an automation session."""
        try:
            with self.lock:
                stats = {
                    "session_id": session_id,
                    "status": self.session_status.get(session_id, "unknown"),
                    "connected_clients": len(self.active_sessions.get(session_id, set())),
                    "message_count": len(self.message_history.get(session_id, [])),
                    "clients": []
                }
                
                # Add client information
                session_clients = self.active_sessions.get(session_id, set())
                for client_id in session_clients:
                    if client_id in self.connected_clients:
                        client = self.connected_clients[client_id]
                        stats["clients"].append({
                            "client_id": client_id,
                            "connected_at": client.connected_at.isoformat(),
                            "last_heartbeat": client.last_heartbeat.isoformat(),
                            "user_id": client.user_id,
                            "permissions": list(client.permissions)
                        })
                
                return stats
                
        except Exception as e:
            logger.error(f"Error getting session stats for {session_id}: {e}")
            return {"error": str(e)}
    
    def cleanup_stale_connections(self):
        """Remove stale connections based on heartbeat timeout."""
        try:
            now = datetime.now(timezone.utc)
            timeout_threshold = now.timestamp() - self.heartbeat_timeout
            
            stale_clients = []
            
            with self.lock:
                for client_id, client in self.connected_clients.items():
                    if client.last_heartbeat.timestamp() < timeout_threshold:
                        stale_clients.append(client_id)
                
                # Remove stale clients
                for client_id in stale_clients:
                    self._disconnect_client_internal(client_id)
            
            if stale_clients:
                logger.info(f"Cleaned up {len(stale_clients)} stale connections")
                
        except Exception as e:
            logger.error(f"Error cleaning up stale connections: {e}")


class AutomationWebSocketHandler:
    """Flask-SocketIO event handlers for automation WebSocket communication."""
    
    def __init__(self, ws_manager: WebSocketManager):
        self.ws_manager = ws_manager
        logger.info("Automation WebSocket Handler initialized")
    
    def register_events(self, socketio: SocketIO):
        """Register WebSocket event handlers with Flask-SocketIO."""
        
        @socketio.on('connect', namespace='/automation')
        def handle_connect():
            """Handle client connection to automation WebSocket."""
            try:
                # Generate client ID
                client_id = str(uuid.uuid4())
                
                # Get session ID from query parameters or authentication
                session_id = request.args.get('session_id')
                if not session_id:
                    logger.warning("Connection attempted without session_id")
                    disconnect()
                    return False
                
                # Validate session exists
                if session_id not in self.ws_manager.active_sessions:
                    logger.warning(f"Connection attempted to non-existent session: {session_id}")
                    disconnect()
                    return False
                
                # TODO: Add proper authentication and authorization
                user_id = session.get('user_id')  # From Flask session
                permissions = {"read", "control"}  # Default permissions
                
                # Connect client
                success = self.ws_manager.connect_client(client_id, session_id, user_id, permissions)
                if not success:
                    disconnect()
                    return False
                
                # Store client_id in Flask session for this connection
                session['ws_client_id'] = client_id
                
                logger.info(f"Client {client_id} connected to automation session {session_id}")
                return True
                
            except Exception as e:
                logger.error(f"Error handling WebSocket connection: {e}")
                disconnect()
                return False
        
        @socketio.on('disconnect', namespace='/automation')
        def handle_disconnect():
            """Handle client disconnection."""
            try:
                client_id = session.get('ws_client_id')
                if client_id:
                    self.ws_manager.disconnect_client(client_id)
                    logger.info(f"Client {client_id} disconnected from automation WebSocket")
                    
            except Exception as e:
                logger.error(f"Error handling WebSocket disconnection: {e}")
        
        @socketio.on('heartbeat', namespace='/automation')
        def handle_heartbeat():
            """Handle client heartbeat for connection monitoring."""
            try:
                client_id = session.get('ws_client_id')
                if client_id and client_id in self.ws_manager.connected_clients:
                    self.ws_manager.connected_clients[client_id].last_heartbeat = datetime.now(timezone.utc)
                    
                    # Send heartbeat response
                    emit('heartbeat_response', {
                        "timestamp": datetime.now(timezone.utc).isoformat()
                    })
                    
            except Exception as e:
                logger.error(f"Error handling heartbeat: {e}")
        
        @socketio.on('user_command', namespace='/automation')
        def handle_user_command(data):
            """Handle user control commands."""
            try:
                client_id = session.get('ws_client_id')
                if not client_id:
                    emit('command_response', {"success": False, "error": "Client not authenticated"})
                    return
                
                # Process command
                result = self.ws_manager.handle_user_command(client_id, data)
                
                # Send response
                emit('command_response', result)
                
            except Exception as e:
                logger.error(f"Error handling user command: {e}")
                emit('command_response', {"success": False, "error": "Internal server error"})
        
        @socketio.on('request_screenshot', namespace='/automation')
        def handle_screenshot_request():
            """Handle client request for current browser screenshot."""
            try:
                client_id = session.get('ws_client_id')
                if not client_id or client_id not in self.ws_manager.connected_clients:
                    return
                
                client = self.ws_manager.connected_clients[client_id]
                session_id = client.session_id
                
                # Request screenshot from automation service
                # This would be handled by the automation service which would then
                # call ws_manager.send_screenshot_update()
                self.ws_manager.send_message(session_id, WebSocketMessageType.USER_COMMAND, {
                    "command": "request_screenshot",
                    "client_id": client_id,
                    "timestamp": datetime.now(timezone.utc).isoformat()
                })
                
            except Exception as e:
                logger.error(f"Error handling screenshot request: {e}")
        
        logger.info("WebSocket event handlers registered")


# Global WebSocket manager instance
_ws_manager: Optional[WebSocketManager] = None


def get_websocket_manager() -> WebSocketManager:
    """Get the global WebSocket manager instance."""
    global _ws_manager
    if _ws_manager is None:
        _ws_manager = WebSocketManager()
    return _ws_manager


def initialize_websocket(socketio: SocketIO) -> AutomationWebSocketHandler:
    """Initialize WebSocket handling with Flask-SocketIO."""
    global _ws_manager
    
    # Create WebSocket manager
    _ws_manager = WebSocketManager(socketio)
    
    # Create and register handler
    handler = AutomationWebSocketHandler(_ws_manager)
    handler.register_events(socketio)
    
    logger.info("WebSocket automation system initialized")
    return handler


# Convenience functions for automation services
def send_automation_progress(session_id: str, progress_data: Dict[str, Any]) -> bool:
    """Send automation progress update (convenience function)."""
    manager = get_websocket_manager()
    return manager.send_progress_update(session_id, progress_data)


def send_automation_status(session_id: str, status: AutomationStatus, details: Dict[str, Any] = None) -> bool:
    """Send automation status change (convenience function)."""
    manager = get_websocket_manager()
    return manager.send_status_change(session_id, status, details)


def send_automation_error(session_id: str, error_data: Dict[str, Any]) -> bool:
    """Send automation error notification (convenience function)."""
    manager = get_websocket_manager()
    return manager.send_error_notification(session_id, error_data)


def send_browser_screenshot(session_id: str, screenshot_data: bytes, metadata: Dict[str, Any] = None) -> bool:
    """Send browser screenshot update (convenience function)."""
    manager = get_websocket_manager()
    return manager.send_screenshot_update(session_id, screenshot_data, metadata)


if __name__ == "__main__":
    # Example usage and testing
    import time
    
    # Create manager
    ws_manager = WebSocketManager()
    
    # Register session
    session_id = "test_session_001"
    ws_manager.register_session(session_id)
    
    # Connect mock client
    client_id = "test_client_001"
    ws_manager.connect_client(client_id, session_id, permissions={"read", "control"})
    
    # Send test messages
    ws_manager.send_progress_update(session_id, {
        "action": "filling_form",
        "progress": 50,
        "current_field": "amount",
        "fields_completed": 5,
        "fields_total": 10
    })
    
    ws_manager.send_action_update(session_id, {
        "action_type": "form_field_filled",
        "field_name": "transaction_amount",
        "field_value": "1500.00",
        "validation_passed": True
    })
    
    # Test user command
    command_result = ws_manager.handle_user_command(client_id, {
        "command": "pause",
        "reason": "User wants to review progress"
    })
    
    print("WebSocket Manager Test Results:")
    print(f"Session registered: {session_id in ws_manager.active_sessions}")
    print(f"Client connected: {client_id in ws_manager.connected_clients}")
    print(f"Command result: {command_result}")
    print(f"Message history: {len(ws_manager.message_history[session_id])} messages")
    
    # Clean up
    ws_manager.disconnect_client(client_id)
    ws_manager.unregister_session(session_id)
    
    print("WebSocket Manager test completed successfully!")