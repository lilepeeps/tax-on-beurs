"""
AutomationSession Model - Browser Automation Session Management

This module defines the AutomationSession model for tracking and managing
browser automation sessions for Belgian tax form completion.
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any, Union
from datetime import datetime, timedelta
from enum import Enum
import json
import uuid


class SessionStatus(Enum):
    """Status of automation session"""
    PENDING = "pending"
    INITIALIZING = "initializing"
    RUNNING = "running"
    PAUSED = "paused"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    TIMEOUT = "timeout"


class SessionType(Enum):
    """Type of automation session"""
    SINGLE_TRANSACTION = "single_transaction"
    BULK_IMPORT = "bulk_import"
    FORM_TEST = "form_test"
    FIELD_MAPPING_TEST = "field_mapping_test"


class ActionType(Enum):
    """Types of automation actions"""
    NAVIGATE = "navigate"
    WAIT_FOR_ELEMENT = "wait_for_element"
    FILL_FIELD = "fill_field"
    CLICK_ELEMENT = "click_element"
    SELECT_OPTION = "select_option"
    UPLOAD_FILE = "upload_file"
    SCREENSHOT = "screenshot"
    VALIDATE_FIELD = "validate_field"
    SUBMIT_FORM = "submit_form"
    WAIT_FOR_NAVIGATION = "wait_for_navigation"
    CUSTOM_SCRIPT = "custom_script"


class ActionStatus(Enum):
    """Status of individual actions"""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"
    RETRYING = "retrying"


@dataclass
class ActionResult:
    """Result of an automation action"""
    action_id: str
    status: ActionStatus
    start_time: datetime
    end_time: Optional[datetime] = None
    success: bool = False
    error_message: Optional[str] = None
    screenshot_path: Optional[str] = None
    element_found: bool = False
    value_set: Optional[str] = None
    retry_count: int = 0
    duration_ms: Optional[int] = None
    
    def __post_init__(self):
        """Calculate duration if end_time is set"""
        if self.end_time and self.start_time:
            delta = self.end_time - self.start_time
            self.duration_ms = int(delta.total_seconds() * 1000)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization"""
        return {
            'action_id': self.action_id,
            'status': self.status.value,
            'start_time': self.start_time.isoformat(),
            'end_time': self.end_time.isoformat() if self.end_time else None,
            'success': self.success,
            'error_message': self.error_message,
            'screenshot_path': self.screenshot_path,
            'element_found': self.element_found,
            'value_set': self.value_set,
            'retry_count': self.retry_count,
            'duration_ms': self.duration_ms
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'ActionResult':
        """Create from dictionary"""
        return cls(
            action_id=data['action_id'],
            status=ActionStatus(data['status']),
            start_time=datetime.fromisoformat(data['start_time']),
            end_time=datetime.fromisoformat(data['end_time']) if data.get('end_time') else None,
            success=data.get('success', False),
            error_message=data.get('error_message'),
            screenshot_path=data.get('screenshot_path'),
            element_found=data.get('element_found', False),
            value_set=data.get('value_set'),
            retry_count=data.get('retry_count', 0),
            duration_ms=data.get('duration_ms')
        )


@dataclass
class AutomationAction:
    """Represents a single automation action"""
    action_id: str
    action_type: ActionType
    target_field: Optional[str] = None
    target_selector: Optional[str] = None
    target_value: Optional[str] = None
    parameters: Dict[str, Any] = field(default_factory=dict)
    timeout_ms: int = 30000
    retry_count: int = 3
    retry_delay_ms: int = 1000
    is_critical: bool = True
    depends_on: Optional[List[str]] = None
    condition: Optional[Dict[str, Any]] = None
    description: Optional[str] = None
    
    # Runtime fields
    result: Optional[ActionResult] = None
    execution_order: int = 0
    
    def __post_init__(self):
        """Post-initialization validation"""
        if not self.action_id:
            self.action_id = str(uuid.uuid4())
        
        if self.depends_on is None:
            self.depends_on = []
    
    def is_ready_to_execute(self, completed_actions: List[str]) -> bool:
        """Check if action is ready to execute based on dependencies"""
        return all(dep in completed_actions for dep in self.depends_on)
    
    def meets_condition(self, context: Dict[str, Any]) -> bool:
        """Check if action condition is met"""
        if not self.condition:
            return True
        
        # Simple condition evaluation
        condition_type = self.condition.get('type')
        if condition_type == 'field_value':
            field = self.condition.get('field')
            expected_value = self.condition.get('value')
            operator = self.condition.get('operator', 'equals')
            
            actual_value = context.get(field)
            
            if operator == 'equals':
                return actual_value == expected_value
            elif operator == 'not_equals':
                return actual_value != expected_value
            elif operator == 'contains':
                return expected_value in str(actual_value) if actual_value else False
            elif operator == 'not_empty':
                return bool(actual_value)
        
        return True
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization"""
        return {
            'action_id': self.action_id,
            'action_type': self.action_type.value,
            'target_field': self.target_field,
            'target_selector': self.target_selector,
            'target_value': self.target_value,
            'parameters': self.parameters,
            'timeout_ms': self.timeout_ms,
            'retry_count': self.retry_count,
            'retry_delay_ms': self.retry_delay_ms,
            'is_critical': self.is_critical,
            'depends_on': self.depends_on,
            'condition': self.condition,
            'description': self.description,
            'result': self.result.to_dict() if self.result else None,
            'execution_order': self.execution_order
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'AutomationAction':
        """Create from dictionary"""
        action = cls(
            action_id=data['action_id'],
            action_type=ActionType(data['action_type']),
            target_field=data.get('target_field'),
            target_selector=data.get('target_selector'),
            target_value=data.get('target_value'),
            parameters=data.get('parameters', {}),
            timeout_ms=data.get('timeout_ms', 30000),
            retry_count=data.get('retry_count', 3),
            retry_delay_ms=data.get('retry_delay_ms', 1000),
            is_critical=data.get('is_critical', True),
            depends_on=data.get('depends_on', []),
            condition=data.get('condition'),
            description=data.get('description')
        )
        
        if data.get('result'):
            action.result = ActionResult.from_dict(data['result'])
        
        action.execution_order = data.get('execution_order', 0)
        return action


@dataclass
class SessionConfiguration:
    """Configuration for automation session"""
    browser_type: str = "chrome"
    headless: bool = False
    window_width: int = 1920
    window_height: int = 1080
    user_data_dir: Optional[str] = None
    download_dir: Optional[str] = None
    timeout_ms: int = 60000
    screenshot_on_error: bool = True
    screenshot_on_action: bool = False
    max_retry_attempts: int = 3
    retry_delay_ms: int = 2000
    navigation_timeout_ms: int = 30000
    element_timeout_ms: int = 10000
    page_load_timeout_ms: int = 30000
    enable_javascript: bool = True
    enable_images: bool = True
    enable_plugins: bool = False
    user_agent: Optional[str] = None
    proxy_config: Optional[Dict[str, str]] = None
    locale: str = "en-US"
    timezone: str = "Europe/Brussels"
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization"""
        return {
            'browser_type': self.browser_type,
            'headless': self.headless,
            'window_width': self.window_width,
            'window_height': self.window_height,
            'user_data_dir': self.user_data_dir,
            'download_dir': self.download_dir,
            'timeout_ms': self.timeout_ms,
            'screenshot_on_error': self.screenshot_on_error,
            'screenshot_on_action': self.screenshot_on_action,
            'max_retry_attempts': self.max_retry_attempts,
            'retry_delay_ms': self.retry_delay_ms,
            'navigation_timeout_ms': self.navigation_timeout_ms,
            'element_timeout_ms': self.element_timeout_ms,
            'page_load_timeout_ms': self.page_load_timeout_ms,
            'enable_javascript': self.enable_javascript,
            'enable_images': self.enable_images,
            'enable_plugins': self.enable_plugins,
            'user_agent': self.user_agent,
            'proxy_config': self.proxy_config,
            'locale': self.locale,
            'timezone': self.timezone
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'SessionConfiguration':
        """Create from dictionary"""
        return cls(**data)


@dataclass
class SessionMetrics:
    """Metrics and statistics for automation session"""
    total_actions: int = 0
    completed_actions: int = 0
    failed_actions: int = 0
    skipped_actions: int = 0
    total_fields_filled: int = 0
    total_errors: int = 0
    total_retries: int = 0
    total_screenshots: int = 0
    avg_action_duration_ms: float = 0.0
    max_action_duration_ms: int = 0
    min_action_duration_ms: int = 0
    total_duration_ms: int = 0
    success_rate: float = 0.0
    
    def update_from_actions(self, actions: List[AutomationAction]) -> None:
        """Update metrics from list of actions"""
        self.total_actions = len(actions)
        
        completed = 0
        failed = 0
        skipped = 0
        fields_filled = 0
        total_retries = 0
        screenshots = 0
        durations = []
        
        for action in actions:
            if action.result:
                if action.result.status == ActionStatus.COMPLETED:
                    completed += 1
                    if action.action_type == ActionType.FILL_FIELD and action.result.success:
                        fields_filled += 1
                elif action.result.status == ActionStatus.FAILED:
                    failed += 1
                elif action.result.status == ActionStatus.SKIPPED:
                    skipped += 1
                
                total_retries += action.result.retry_count
                
                if action.result.screenshot_path:
                    screenshots += 1
                
                if action.result.duration_ms:
                    durations.append(action.result.duration_ms)
        
        self.completed_actions = completed
        self.failed_actions = failed
        self.skipped_actions = skipped
        self.total_fields_filled = fields_filled
        self.total_errors = failed
        self.total_retries = total_retries
        self.total_screenshots = screenshots
        
        if durations:
            self.avg_action_duration_ms = sum(durations) / len(durations)
            self.max_action_duration_ms = max(durations)
            self.min_action_duration_ms = min(durations)
            self.total_duration_ms = sum(durations)
        
        if self.total_actions > 0:
            self.success_rate = self.completed_actions / self.total_actions
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization"""
        return {
            'total_actions': self.total_actions,
            'completed_actions': self.completed_actions,
            'failed_actions': self.failed_actions,
            'skipped_actions': self.skipped_actions,
            'total_fields_filled': self.total_fields_filled,
            'total_errors': self.total_errors,
            'total_retries': self.total_retries,
            'total_screenshots': self.total_screenshots,
            'avg_action_duration_ms': self.avg_action_duration_ms,
            'max_action_duration_ms': self.max_action_duration_ms,
            'min_action_duration_ms': self.min_action_duration_ms,
            'total_duration_ms': self.total_duration_ms,
            'success_rate': self.success_rate
        }


@dataclass
class AutomationSession:
    """Complete automation session for Belgian tax form completion"""
    session_id: str
    session_type: SessionType
    form_mapping_id: str
    target_url: str
    transaction_data: Dict[str, Any]
    actions: List[AutomationAction]
    configuration: SessionConfiguration
    
    # Status and tracking
    status: SessionStatus = SessionStatus.PENDING
    created_at: datetime = field(default_factory=datetime.now)
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    last_activity_at: Optional[datetime] = None
    
    # Results and metrics
    metrics: SessionMetrics = field(default_factory=SessionMetrics)
    error_messages: List[str] = field(default_factory=list)
    screenshots: List[str] = field(default_factory=list)
    log_entries: List[Dict[str, Any]] = field(default_factory=list)
    
    # Runtime state
    current_action_index: int = 0
    browser_context: Optional[Dict[str, Any]] = None
    form_data_filled: Dict[str, str] = field(default_factory=dict)
    
    # User control
    user_paused: bool = False
    auto_pause_on_error: bool = True
    allow_user_intervention: bool = True
    
    # Session limits
    max_duration_minutes: int = 30
    max_retries_per_action: int = 3
    
    def __post_init__(self):
        """Post-initialization validation"""
        if not self.session_id:
            self.session_id = str(uuid.uuid4())
        
        # Sort actions by execution order
        self.actions.sort(key=lambda x: x.execution_order)
        
        # Update metrics
        self.metrics.update_from_actions(self.actions)
    
    def get_current_action(self) -> Optional[AutomationAction]:
        """Get the current action to execute"""
        if 0 <= self.current_action_index < len(self.actions):
            return self.actions[self.current_action_index]
        return None
    
    def get_next_action(self) -> Optional[AutomationAction]:
        """Get the next action to execute"""
        next_index = self.current_action_index + 1
        if next_index < len(self.actions):
            return self.actions[next_index]
        return None
    
    def advance_to_next_action(self) -> bool:
        """Advance to the next action"""
        if self.current_action_index + 1 < len(self.actions):
            self.current_action_index += 1
            return True
        return False
    
    def get_completed_action_ids(self) -> List[str]:
        """Get list of completed action IDs"""
        return [
            action.action_id for action in self.actions
            if action.result and action.result.status == ActionStatus.COMPLETED
        ]
    
    def get_failed_actions(self) -> List[AutomationAction]:
        """Get list of failed actions"""
        return [
            action for action in self.actions
            if action.result and action.result.status == ActionStatus.FAILED
        ]
    
    def get_progress_percentage(self) -> float:
        """Get session progress as percentage"""
        if not self.actions:
            return 0.0
        
        completed_count = sum(
            1 for action in self.actions
            if action.result and action.result.status in [ActionStatus.COMPLETED, ActionStatus.SKIPPED]
        )
        
        return (completed_count / len(self.actions)) * 100
    
    def is_expired(self) -> bool:
        """Check if session has exceeded maximum duration"""
        if not self.started_at:
            return False
        
        elapsed = datetime.now() - self.started_at
        return elapsed > timedelta(minutes=self.max_duration_minutes)
    
    def can_continue(self) -> bool:
        """Check if session can continue executing"""
        return (
            self.status in [SessionStatus.RUNNING, SessionStatus.PAUSED] and
            not self.is_expired() and
            self.current_action_index < len(self.actions)
        )
    
    def add_log_entry(self, level: str, message: str, action_id: Optional[str] = None) -> None:
        """Add a log entry to the session"""
        entry = {
            'timestamp': datetime.now().isoformat(),
            'level': level,
            'message': message,
            'action_id': action_id
        }
        self.log_entries.append(entry)
        self.last_activity_at = datetime.now()
    
    def add_error(self, error_message: str, action_id: Optional[str] = None) -> None:
        """Add an error to the session"""
        self.error_messages.append(error_message)
        self.add_log_entry('ERROR', error_message, action_id)
    
    def add_screenshot(self, screenshot_path: str) -> None:
        """Add a screenshot to the session"""
        self.screenshots.append(screenshot_path)
        self.add_log_entry('INFO', f'Screenshot saved: {screenshot_path}')
    
    def pause(self) -> None:
        """Pause the session"""
        self.status = SessionStatus.PAUSED
        self.user_paused = True
        self.add_log_entry('INFO', 'Session paused by user')
    
    def resume(self) -> None:
        """Resume the session"""
        if self.status == SessionStatus.PAUSED:
            self.status = SessionStatus.RUNNING
            self.user_paused = False
            self.add_log_entry('INFO', 'Session resumed by user')
    
    def cancel(self) -> None:
        """Cancel the session"""
        self.status = SessionStatus.CANCELLED
        self.completed_at = datetime.now()
        self.add_log_entry('INFO', 'Session cancelled by user')
    
    def complete(self) -> None:
        """Mark session as completed"""
        self.status = SessionStatus.COMPLETED
        self.completed_at = datetime.now()
        self.metrics.update_from_actions(self.actions)
        self.add_log_entry('INFO', 'Session completed successfully')
    
    def fail(self, error_message: str) -> None:
        """Mark session as failed"""
        self.status = SessionStatus.FAILED
        self.completed_at = datetime.now()
        self.add_error(f'Session failed: {error_message}')
        self.metrics.update_from_actions(self.actions)
    
    def start(self) -> None:
        """Start the session"""
        self.status = SessionStatus.RUNNING
        self.started_at = datetime.now()
        self.last_activity_at = datetime.now()
        self.add_log_entry('INFO', 'Session started')
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization"""
        return {
            'session_id': self.session_id,
            'session_type': self.session_type.value,
            'form_mapping_id': self.form_mapping_id,
            'target_url': self.target_url,
            'transaction_data': self.transaction_data,
            'actions': [action.to_dict() for action in self.actions],
            'configuration': self.configuration.to_dict(),
            'status': self.status.value,
            'created_at': self.created_at.isoformat(),
            'started_at': self.started_at.isoformat() if self.started_at else None,
            'completed_at': self.completed_at.isoformat() if self.completed_at else None,
            'last_activity_at': self.last_activity_at.isoformat() if self.last_activity_at else None,
            'metrics': self.metrics.to_dict(),
            'error_messages': self.error_messages,
            'screenshots': self.screenshots,
            'log_entries': self.log_entries,
            'current_action_index': self.current_action_index,
            'browser_context': self.browser_context,
            'form_data_filled': self.form_data_filled,
            'user_paused': self.user_paused,
            'auto_pause_on_error': self.auto_pause_on_error,
            'allow_user_intervention': self.allow_user_intervention,
            'max_duration_minutes': self.max_duration_minutes,
            'max_retries_per_action': self.max_retries_per_action
        }
    
    def to_json(self) -> str:
        """Convert to JSON string"""
        return json.dumps(self.to_dict(), indent=2)
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'AutomationSession':
        """Create from dictionary"""
        actions = [AutomationAction.from_dict(a) for a in data['actions']]
        configuration = SessionConfiguration.from_dict(data['configuration'])
        
        session = cls(
            session_id=data['session_id'],
            session_type=SessionType(data['session_type']),
            form_mapping_id=data['form_mapping_id'],
            target_url=data['target_url'],
            transaction_data=data['transaction_data'],
            actions=actions,
            configuration=configuration
        )
        
        # Set additional fields
        session.status = SessionStatus(data['status'])
        session.created_at = datetime.fromisoformat(data['created_at'])
        session.started_at = datetime.fromisoformat(data['started_at']) if data.get('started_at') else None
        session.completed_at = datetime.fromisoformat(data['completed_at']) if data.get('completed_at') else None
        session.last_activity_at = datetime.fromisoformat(data['last_activity_at']) if data.get('last_activity_at') else None
        
        session.metrics = SessionMetrics(**data.get('metrics', {}))
        session.error_messages = data.get('error_messages', [])
        session.screenshots = data.get('screenshots', [])
        session.log_entries = data.get('log_entries', [])
        session.current_action_index = data.get('current_action_index', 0)
        session.browser_context = data.get('browser_context')
        session.form_data_filled = data.get('form_data_filled', {})
        session.user_paused = data.get('user_paused', False)
        session.auto_pause_on_error = data.get('auto_pause_on_error', True)
        session.allow_user_intervention = data.get('allow_user_intervention', True)
        session.max_duration_minutes = data.get('max_duration_minutes', 30)
        session.max_retries_per_action = data.get('max_retries_per_action', 3)
        
        return session
    
    @classmethod
    def from_json(cls, json_str: str) -> 'AutomationSession':
        """Create from JSON string"""
        data = json.loads(json_str)
        return cls.from_dict(data)


# Helper functions for creating automation sessions

def create_single_transaction_session(
    form_mapping_id: str,
    target_url: str,
    transaction_data: Dict[str, Any],
    browser_config: Optional[SessionConfiguration] = None
) -> AutomationSession:
    """Create a session for filling a single transaction"""
    
    if browser_config is None:
        browser_config = SessionConfiguration()
    
    # Create basic actions for single transaction
    actions = [
        AutomationAction(
            action_id="navigate",
            action_type=ActionType.NAVIGATE,
            target_value=target_url,
            description="Navigate to tax form page",
            execution_order=1
        ),
        AutomationAction(
            action_id="wait_page_load",
            action_type=ActionType.WAIT_FOR_ELEMENT,
            target_selector="body",
            description="Wait for page to load",
            execution_order=2,
            depends_on=["navigate"]
        ),
        AutomationAction(
            action_id="screenshot_initial",
            action_type=ActionType.SCREENSHOT,
            description="Take initial screenshot",
            execution_order=3,
            depends_on=["wait_page_load"],
            is_critical=False
        )
    ]
    
    # Add field filling actions for each transaction field
    order = 4
    for field_name, value in transaction_data.items():
        if value is not None and str(value).strip():
            action = AutomationAction(
                action_id=f"fill_{field_name}",
                action_type=ActionType.FILL_FIELD,
                target_field=field_name,
                target_value=str(value),
                description=f"Fill field: {field_name}",
                execution_order=order,
                depends_on=["screenshot_initial"]
            )
            actions.append(action)
            order += 1
    
    # Add final screenshot and form submission placeholder
    actions.extend([
        AutomationAction(
            action_id="screenshot_final",
            action_type=ActionType.SCREENSHOT,
            description="Take final screenshot before submission",
            execution_order=order,
            is_critical=False
        ),
        AutomationAction(
            action_id="pause_for_review",
            action_type=ActionType.WAIT_FOR_ELEMENT,
            target_selector="#user-review-complete",
            description="Pause for user review - do not auto-submit",
            execution_order=order + 1,
            timeout_ms=300000,  # 5 minutes
            is_critical=False
        )
    ])
    
    return AutomationSession(
        session_id=str(uuid.uuid4()),
        session_type=SessionType.SINGLE_TRANSACTION,
        form_mapping_id=form_mapping_id,
        target_url=target_url,
        transaction_data=transaction_data,
        actions=actions,
        configuration=browser_config
    )


def create_bulk_import_session(
    form_mapping_id: str,
    target_url: str,
    transactions: List[Dict[str, Any]],
    browser_config: Optional[SessionConfiguration] = None
) -> AutomationSession:
    """Create a session for bulk import of multiple transactions"""
    
    if browser_config is None:
        browser_config = SessionConfiguration()
    
    actions = []
    order = 1
    
    # Initial navigation and setup
    actions.extend([
        AutomationAction(
            action_id="navigate",
            action_type=ActionType.NAVIGATE,
            target_value=target_url,
            description="Navigate to tax form page",
            execution_order=order
        ),
        AutomationAction(
            action_id="wait_page_load",
            action_type=ActionType.WAIT_FOR_ELEMENT,
            target_selector="body",
            description="Wait for page to load",
            execution_order=order + 1,
            depends_on=["navigate"]
        )
    ])
    order += 2
    
    # Process each transaction
    for i, transaction_data in enumerate(transactions):
        transaction_id = f"txn_{i}"
        
        # Screenshot before each transaction
        actions.append(AutomationAction(
            action_id=f"screenshot_{transaction_id}",
            action_type=ActionType.SCREENSHOT,
            description=f"Screenshot before transaction {i+1}",
            execution_order=order,
            is_critical=False
        ))
        order += 1
        
        # Fill fields for this transaction
        for field_name, value in transaction_data.items():
            if value is not None and str(value).strip():
                action = AutomationAction(
                    action_id=f"{transaction_id}_fill_{field_name}",
                    action_type=ActionType.FILL_FIELD,
                    target_field=field_name,
                    target_value=str(value),
                    description=f"Transaction {i+1}: Fill {field_name}",
                    execution_order=order,
                    depends_on=[f"screenshot_{transaction_id}"]
                )
                actions.append(action)
                order += 1
        
        # Add transaction (if there's an "add transaction" button)
        actions.append(AutomationAction(
            action_id=f"{transaction_id}_add",
            action_type=ActionType.CLICK_ELEMENT,
            target_selector="#add-transaction",
            description=f"Add transaction {i+1} to form",
            execution_order=order,
            is_critical=False
        ))
        order += 1
    
    # Final review pause
    actions.append(AutomationAction(
        action_id="final_review",
        action_type=ActionType.WAIT_FOR_ELEMENT,
        target_selector="#bulk-review-complete",
        description="Pause for user review of all transactions",
        execution_order=order,
        timeout_ms=600000,  # 10 minutes
        is_critical=False
    ))
    
    return AutomationSession(
        session_id=str(uuid.uuid4()),
        session_type=SessionType.BULK_IMPORT,
        form_mapping_id=form_mapping_id,
        target_url=target_url,
        transaction_data={"transactions": transactions, "count": len(transactions)},
        actions=actions,
        configuration=browser_config
    )


if __name__ == "__main__":
    # Example usage
    sample_transaction = {
        "transaction_date": "01/12/2024",
        "transaction_type": "BUY",
        "isin": "US0378331005",
        "quantity": "100",
        "price": "150.25",
        "currency": "USD",
        "exchange": "NASDAQ",
        "broker": "Interactive Brokers"
    }
    
    # Create a single transaction session
    session = create_single_transaction_session(
        form_mapping_id="belgian_stock_transaction_v1",
        target_url="https://tax.gov.be/forms/stock-transaction",
        transaction_data=sample_transaction
    )
    
    print(f"Created session {session.session_id}")
    print(f"Session has {len(session.actions)} actions")
    print(f"Progress: {session.get_progress_percentage():.1f}%")
    
    # Save to JSON file
    with open("sample_session.json", "w") as f:
        f.write(session.to_json())
    
    print("Session saved to sample_session.json")