"""
Browser Automation Service - Core Service for Browser Automation

This module provides the main browser automation service using Playwright
for automated Belgian tax form completion with session management and 
real-time progress updates.
"""

import asyncio
import json
import os
import sys
import traceback
from pathlib import Path
from typing import Dict, List, Optional, Any, Callable, Union
from datetime import datetime, timedelta
import uuid

# Playwright imports
try:
    from playwright.async_api import (
        async_playwright, Browser, BrowserContext, Page,
        ElementHandle, TimeoutError as PlaywrightTimeoutError
    )
    PLAYWRIGHT_AVAILABLE = True
except ImportError:
    PLAYWRIGHT_AVAILABLE = False
    print("Warning: Playwright not installed. Run: pip install playwright")

# Local imports
from models.automation_session import (
    AutomationSession, AutomationAction, ActionResult, SessionStatus,
    ActionStatus, ActionType, SessionType, SessionConfiguration
)
from models.form_mapping import FormMapping, FormMappingManager


class BrowserAutomationError(Exception):
    """Base exception for browser automation errors"""
    pass


class SessionNotFoundError(BrowserAutomationError):
    """Raised when session is not found"""
    pass


class PlaywrightNotAvailableError(BrowserAutomationError):
    """Raised when Playwright is not available"""
    pass


class AutomationTimeoutError(BrowserAutomationError):
    """Raised when automation times out"""
    pass


class ElementNotFoundError(BrowserAutomationError):
    """Raised when element cannot be found"""
    pass


class ProgressCallback:
    """Callback interface for automation progress updates"""
    
    def __init__(self, callback_func: Optional[Callable[[Dict[str, Any]], None]] = None):
        self.callback_func = callback_func
        self.websocket_clients: List[Any] = []
    
    async def update(self, session_id: str, status: str, progress: float, 
                    message: str = "", action_id: str = "", extra_data: Dict[str, Any] = None) -> None:
        """Send progress update"""
        update_data = {
            'session_id': session_id,
            'status': status,
            'progress': progress,
            'message': message,
            'action_id': action_id,
            'timestamp': datetime.now().isoformat(),
            'extra_data': extra_data or {}
        }
        
        if self.callback_func:
            self.callback_func(update_data)
        
        # Send to WebSocket clients
        for client in self.websocket_clients:
            try:
                await client.send_text(json.dumps(update_data))
            except Exception as e:
                print(f"Error sending WebSocket update: {e}")
    
    def add_websocket_client(self, client) -> None:
        """Add WebSocket client for real-time updates"""
        self.websocket_clients.append(client)
    
    def remove_websocket_client(self, client) -> None:
        """Remove WebSocket client"""
        if client in self.websocket_clients:
            self.websocket_clients.remove(client)


class BrowserManager:
    """Manages browser lifecycle and context creation"""
    
    def __init__(self):
        self.playwright = None
        self.browsers: Dict[str, Browser] = {}
        self.contexts: Dict[str, BrowserContext] = {}
        self.pages: Dict[str, Page] = {}
        self.is_initialized = False
    
    async def initialize(self) -> None:
        """Initialize Playwright"""
        if not PLAYWRIGHT_AVAILABLE:
            raise PlaywrightNotAvailableError("Playwright is not installed")
        
        self.playwright = await async_playwright().start()
        self.is_initialized = True
    
    async def create_browser(self, config: SessionConfiguration, session_id: str) -> Browser:
        """Create browser instance with configuration"""
        if not self.is_initialized:
            await self.initialize()
        
        browser_args = []
        
        # Configure browser based on type
        if config.browser_type.lower() == "chrome":
            browser = await self.playwright.chromium.launch(
                headless=config.headless,
                args=browser_args
            )
        elif config.browser_type.lower() == "firefox":
            browser = await self.playwright.firefox.launch(
                headless=config.headless,
                args=browser_args
            )
        elif config.browser_type.lower() == "webkit":
            browser = await self.playwright.webkit.launch(
                headless=config.headless,
                args=browser_args
            )
        else:
            # Default to Chromium
            browser = await self.playwright.chromium.launch(
                headless=config.headless,
                args=browser_args
            )
        
        self.browsers[session_id] = browser
        return browser
    
    async def create_context(self, browser: Browser, config: SessionConfiguration, 
                           session_id: str) -> BrowserContext:
        """Create browser context with configuration"""
        context_options = {
            'viewport': {
                'width': config.window_width,
                'height': config.window_height
            },
            'locale': config.locale,
            'timezone_id': config.timezone,
            'permissions': [],
            'javascript_enabled': config.enable_javascript,
            'accept_downloads': True
        }
        
        # Set user agent if specified
        if config.user_agent:
            context_options['user_agent'] = config.user_agent
        
        # Set download directory
        if config.download_dir:
            context_options['accept_downloads'] = True
            # Note: Playwright handles downloads differently
        
        # Set user data directory
        if config.user_data_dir:
            context_options['storage_state'] = config.user_data_dir
        
        # Set proxy if specified
        if config.proxy_config:
            context_options['proxy'] = config.proxy_config
        
        context = await browser.new_context(**context_options)
        
        # Set timeouts
        context.set_default_timeout(config.element_timeout_ms)
        context.set_default_navigation_timeout(config.navigation_timeout_ms)
        
        self.contexts[session_id] = context
        return context
    
    async def create_page(self, context: BrowserContext, session_id: str) -> Page:
        """Create new page in context"""
        page = await context.new_page()
        
        # Set page timeouts
        page.set_default_timeout(30000)
        page.set_default_navigation_timeout(30000)
        
        self.pages[session_id] = page
        return page
    
    async def cleanup_session(self, session_id: str) -> None:
        """Clean up browser resources for session"""
        if session_id in self.pages:
            try:
                await self.pages[session_id].close()
            except Exception:
                pass
            del self.pages[session_id]
        
        if session_id in self.contexts:
            try:
                await self.contexts[session_id].close()
            except Exception:
                pass
            del self.contexts[session_id]
        
        if session_id in self.browsers:
            try:
                await self.browsers[session_id].close()
            except Exception:
                pass
            del self.browsers[session_id]
    
    async def cleanup_all(self) -> None:
        """Clean up all browser resources"""
        session_ids = list(self.browsers.keys())
        for session_id in session_ids:
            await self.cleanup_session(session_id)
        
        if self.playwright:
            await self.playwright.stop()


class ElementSelector:
    """Enhanced element selection with fallback strategies"""
    
    def __init__(self, page: Page):
        self.page = page
    
    async def find_element(self, selectors: List[str], timeout: int = 10000) -> Optional[ElementHandle]:
        """Find element using multiple selector strategies with fallbacks"""
        for selector in selectors:
            try:
                element = await self.page.wait_for_selector(selector, timeout=timeout)
                if element:
                    # Verify element is visible and enabled
                    is_visible = await element.is_visible()
                    is_enabled = await element.is_enabled()
                    if is_visible and is_enabled:
                        return element
            except PlaywrightTimeoutError:
                continue
            except Exception:
                continue
        
        return None
    
    async def find_element_by_text(self, text: str, tag: str = "*", timeout: int = 10000) -> Optional[ElementHandle]:
        """Find element by text content"""
        try:
            selector = f"{tag}:has-text('{text}')"
            return await self.page.wait_for_selector(selector, timeout=timeout)
        except PlaywrightTimeoutError:
            return None
    
    async def find_element_by_placeholder(self, placeholder: str, timeout: int = 10000) -> Optional[ElementHandle]:
        """Find input element by placeholder text"""
        try:
            selector = f"input[placeholder*='{placeholder}']"
            return await self.page.wait_for_selector(selector, timeout=timeout)
        except PlaywrightTimeoutError:
            return None
    
    async def find_form_field(self, field_name: str, field_selectors: List[str], timeout: int = 10000) -> Optional[ElementHandle]:
        """Find form field using multiple strategies"""
        # Try provided selectors first
        element = await self.find_element(field_selectors, timeout)
        if element:
            return element
        
        # Fallback strategies
        fallback_selectors = [
            f"[name='{field_name}']",
            f"[id='{field_name}']",
            f"[data-field='{field_name}']",
            f"input[placeholder*='{field_name}']",
            f"label:has-text('{field_name}') + input",
            f"label:has-text('{field_name}') input"
        ]
        
        return await self.find_element(fallback_selectors, timeout)


class ActionExecutor:
    """Executes automation actions on the browser page"""
    
    def __init__(self, page: Page, form_mapping: FormMapping, progress_callback: ProgressCallback):
        self.page = page
        self.form_mapping = form_mapping
        self.progress_callback = progress_callback
        self.element_selector = ElementSelector(page)
    
    async def execute_action(self, action: AutomationAction, session_id: str) -> ActionResult:
        """Execute a single automation action"""
        start_time = datetime.now()
        result = ActionResult(
            action_id=action.action_id,
            status=ActionStatus.RUNNING,
            start_time=start_time
        )
        
        try:
            await self.progress_callback.update(
                session_id=session_id,
                status="action_start",
                progress=0.0,
                message=f"Starting action: {action.description or action.action_type.value}",
                action_id=action.action_id
            )
            
            if action.action_type == ActionType.NAVIGATE:
                await self._execute_navigate(action, result)
            elif action.action_type == ActionType.WAIT_FOR_ELEMENT:
                await self._execute_wait_for_element(action, result)
            elif action.action_type == ActionType.FILL_FIELD:
                await self._execute_fill_field(action, result)
            elif action.action_type == ActionType.CLICK_ELEMENT:
                await self._execute_click_element(action, result)
            elif action.action_type == ActionType.SELECT_OPTION:
                await self._execute_select_option(action, result)
            elif action.action_type == ActionType.UPLOAD_FILE:
                await self._execute_upload_file(action, result)
            elif action.action_type == ActionType.SCREENSHOT:
                await self._execute_screenshot(action, result)
            elif action.action_type == ActionType.VALIDATE_FIELD:
                await self._execute_validate_field(action, result)
            elif action.action_type == ActionType.SUBMIT_FORM:
                await self._execute_submit_form(action, result)
            elif action.action_type == ActionType.WAIT_FOR_NAVIGATION:
                await self._execute_wait_for_navigation(action, result)
            elif action.action_type == ActionType.CUSTOM_SCRIPT:
                await self._execute_custom_script(action, result)
            else:
                raise BrowserAutomationError(f"Unsupported action type: {action.action_type}")
            
            result.status = ActionStatus.COMPLETED
            result.success = True
            
        except Exception as e:
            result.status = ActionStatus.FAILED
            result.success = False
            result.error_message = str(e)
            
            # Take error screenshot
            try:
                screenshot_path = await self._take_error_screenshot(action.action_id)
                result.screenshot_path = screenshot_path
            except Exception:
                pass
        
        finally:
            result.end_time = datetime.now()
            
            await self.progress_callback.update(
                session_id=session_id,
                status="action_complete",
                progress=100.0 if result.success else 0.0,
                message=f"Action {result.status.value}: {action.description or action.action_type.value}",
                action_id=action.action_id,
                extra_data={"success": result.success, "error": result.error_message}
            )
        
        return result
    
    async def _execute_navigate(self, action: AutomationAction, result: ActionResult) -> None:
        """Execute navigation action"""
        url = action.target_value
        await self.page.goto(url, timeout=action.timeout_ms)
        result.element_found = True
    
    async def _execute_wait_for_element(self, action: AutomationAction, result: ActionResult) -> None:
        """Execute wait for element action"""
        selector = action.target_selector
        element = await self.page.wait_for_selector(selector, timeout=action.timeout_ms)
        result.element_found = element is not None
    
    async def _execute_fill_field(self, action: AutomationAction, result: ActionResult) -> None:
        """Execute fill field action"""
        field_name = action.target_field
        value = action.target_value
        
        # Get field mapping
        field_mapping = self.form_mapping.get_field_mapping(field_name)
        if not field_mapping:
            raise ElementNotFoundError(f"No mapping found for field: {field_name}")
        
        # Build selectors list
        selectors = []
        for selector in field_mapping.selectors:
            selectors.append(selector.to_playwright_selector())
        
        # Find element
        element = await self.element_selector.find_form_field(field_name, selectors, action.timeout_ms)
        if not element:
            raise ElementNotFoundError(f"Could not find field: {field_name}")
        
        result.element_found = True
        
        # Clear existing value and fill new value
        await element.clear()
        await element.fill(value)
        
        # Verify value was set
        actual_value = await element.input_value()
        result.value_set = actual_value
        
        if actual_value != value:
            raise BrowserAutomationError(f"Field value mismatch. Expected: {value}, Actual: {actual_value}")
    
    async def _execute_click_element(self, action: AutomationAction, result: ActionResult) -> None:
        """Execute click element action"""
        selector = action.target_selector
        element = await self.page.wait_for_selector(selector, timeout=action.timeout_ms)
        if not element:
            raise ElementNotFoundError(f"Could not find element: {selector}")
        
        result.element_found = True
        await element.click()
    
    async def _execute_select_option(self, action: AutomationAction, result: ActionResult) -> None:
        """Execute select option action"""
        selector = action.target_selector
        value = action.target_value
        
        element = await self.page.wait_for_selector(selector, timeout=action.timeout_ms)
        if not element:
            raise ElementNotFoundError(f"Could not find select element: {selector}")
        
        result.element_found = True
        await element.select_option(value=value)
        result.value_set = value
    
    async def _execute_upload_file(self, action: AutomationAction, result: ActionResult) -> None:
        """Execute file upload action"""
        selector = action.target_selector
        file_path = action.target_value
        
        element = await self.page.wait_for_selector(selector, timeout=action.timeout_ms)
        if not element:
            raise ElementNotFoundError(f"Could not find file input: {selector}")
        
        result.element_found = True
        await element.set_input_files(file_path)
        result.value_set = file_path
    
    async def _execute_screenshot(self, action: AutomationAction, result: ActionResult) -> None:
        """Execute screenshot action"""
        # Create screenshots directory
        os.makedirs("screenshots", exist_ok=True)
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"screenshot_{action.action_id}_{timestamp}.png"
        filepath = os.path.join("screenshots", filename)
        
        await self.page.screenshot(path=filepath, full_page=True)
        result.screenshot_path = filepath
        result.element_found = True
    
    async def _execute_validate_field(self, action: AutomationAction, result: ActionResult) -> None:
        """Execute field validation action"""
        field_name = action.target_field
        expected_value = action.target_value
        
        # Get field mapping
        field_mapping = self.form_mapping.get_field_mapping(field_name)
        if not field_mapping:
            raise ElementNotFoundError(f"No mapping found for field: {field_name}")
        
        # Build selectors list
        selectors = []
        for selector in field_mapping.selectors:
            selectors.append(selector.to_playwright_selector())
        
        # Find element
        element = await self.element_selector.find_form_field(field_name, selectors, action.timeout_ms)
        if not element:
            raise ElementNotFoundError(f"Could not find field: {field_name}")
        
        result.element_found = True
        
        # Get actual value
        actual_value = await element.input_value()
        result.value_set = actual_value
        
        # Validate
        if actual_value != expected_value:
            raise BrowserAutomationError(f"Validation failed. Expected: {expected_value}, Actual: {actual_value}")
    
    async def _execute_submit_form(self, action: AutomationAction, result: ActionResult) -> None:
        """Execute form submission action"""
        selector = action.target_selector or "form [type='submit']"
        element = await self.page.wait_for_selector(selector, timeout=action.timeout_ms)
        if not element:
            raise ElementNotFoundError(f"Could not find submit button: {selector}")
        
        result.element_found = True
        
        # Click submit and wait for navigation if specified
        async with self.page.expect_navigation(timeout=action.timeout_ms):
            await element.click()
    
    async def _execute_wait_for_navigation(self, action: AutomationAction, result: ActionResult) -> None:
        """Execute wait for navigation action"""
        await self.page.wait_for_load_state("networkidle", timeout=action.timeout_ms)
        result.element_found = True
    
    async def _execute_custom_script(self, action: AutomationAction, result: ActionResult) -> None:
        """Execute custom JavaScript"""
        script = action.target_value
        result_value = await self.page.evaluate(script)
        result.value_set = str(result_value) if result_value else None
        result.element_found = True
    
    async def _take_error_screenshot(self, action_id: str) -> str:
        """Take screenshot on error"""
        try:
            os.makedirs("screenshots/errors", exist_ok=True)
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"error_{action_id}_{timestamp}.png"
            filepath = os.path.join("screenshots/errors", filename)
            await self.page.screenshot(path=filepath, full_page=True)
            return filepath
        except Exception:
            return ""


class BrowserAutomationService:
    """Main browser automation service"""
    
    def __init__(self):
        self.active_sessions: Dict[str, AutomationSession] = {}
        self.browser_manager = BrowserManager()
        self.form_mapping_manager = FormMappingManager()
        self.progress_callbacks: Dict[str, ProgressCallback] = {}
        self.is_initialized = False
    
    async def initialize(self) -> None:
        """Initialize the automation service"""
        if not PLAYWRIGHT_AVAILABLE:
            raise PlaywrightNotAvailableError("Playwright is not installed")
        
        await self.browser_manager.initialize()
        self.is_initialized = True
    
    async def create_session(self, session: AutomationSession) -> str:
        """Create and register a new automation session"""
        if not self.is_initialized:
            await self.initialize()
        
        session_id = session.session_id
        self.active_sessions[session_id] = session
        self.progress_callbacks[session_id] = ProgressCallback()
        
        return session_id
    
    async def start_session(self, session_id: str) -> None:
        """Start an automation session"""
        if session_id not in self.active_sessions:
            raise SessionNotFoundError(f"Session not found: {session_id}")
        
        session = self.active_sessions[session_id]
        progress_callback = self.progress_callbacks[session_id]
        
        try:
            # Load form mapping
            form_mapping = self.form_mapping_manager.load_mapping(session.form_mapping_id)
            if not form_mapping:
                raise BrowserAutomationError(f"Form mapping not found: {session.form_mapping_id}")
            
            # Initialize browser
            browser = await self.browser_manager.create_browser(session.configuration, session_id)
            context = await self.browser_manager.create_context(browser, session.configuration, session_id)
            page = await self.browser_manager.create_page(context, session_id)
            
            # Start session
            session.start()
            
            await progress_callback.update(
                session_id=session_id,
                status="session_started",
                progress=0.0,
                message="Browser automation session started"
            )
            
            # Execute actions
            action_executor = ActionExecutor(page, form_mapping, progress_callback)
            
            while session.can_continue():
                # Check for user pause
                if session.user_paused:
                    await progress_callback.update(
                        session_id=session_id,
                        status="paused",
                        progress=session.get_progress_percentage(),
                        message="Session paused by user"
                    )
                    await asyncio.sleep(1)
                    continue
                
                current_action = session.get_current_action()
                if not current_action:
                    break
                
                # Check if action is ready to execute
                completed_action_ids = session.get_completed_action_ids()
                if not current_action.is_ready_to_execute(completed_action_ids):
                    session.add_error(f"Action {current_action.action_id} dependencies not met")
                    break
                
                # Check action condition
                if not current_action.meets_condition(session.form_data_filled):
                    session.add_log_entry('INFO', f"Skipping action {current_action.action_id} - condition not met")
                    current_action.result = ActionResult(
                        action_id=current_action.action_id,
                        status=ActionStatus.SKIPPED,
                        start_time=datetime.now(),
                        end_time=datetime.now(),
                        success=True
                    )
                    session.advance_to_next_action()
                    continue
                
                # Execute action with retries
                retry_count = 0
                max_retries = min(current_action.retry_count, session.max_retries_per_action)
                
                while retry_count <= max_retries:
                    try:
                        result = await action_executor.execute_action(current_action, session_id)
                        current_action.result = result
                        
                        if result.success:
                            # Update session data
                            if current_action.action_type == ActionType.FILL_FIELD and current_action.target_field:
                                session.form_data_filled[current_action.target_field] = current_action.target_value
                            break
                        else:
                            retry_count += 1
                            if retry_count <= max_retries:
                                await asyncio.sleep(current_action.retry_delay_ms / 1000)
                                await progress_callback.update(
                                    session_id=session_id,
                                    status="retrying",
                                    progress=session.get_progress_percentage(),
                                    message=f"Retrying action {current_action.action_id} (attempt {retry_count})",
                                    action_id=current_action.action_id
                                )
                    except Exception as e:
                        result = ActionResult(
                            action_id=current_action.action_id,
                            status=ActionStatus.FAILED,
                            start_time=datetime.now(),
                            end_time=datetime.now(),
                            success=False,
                            error_message=str(e),
                            retry_count=retry_count
                        )
                        current_action.result = result
                        retry_count += 1
                        
                        if retry_count <= max_retries:
                            await asyncio.sleep(current_action.retry_delay_ms / 1000)
                        else:
                            session.add_error(f"Action {current_action.action_id} failed after {max_retries} retries: {e}")
                            if current_action.is_critical:
                                session.fail(f"Critical action failed: {current_action.action_id}")
                                break
                
                # Check if action failed and is critical
                if current_action.result and not current_action.result.success and current_action.is_critical:
                    session.fail(f"Critical action failed: {current_action.action_id}")
                    break
                
                # Advance to next action
                session.advance_to_next_action()
                
                # Update progress
                progress = session.get_progress_percentage()
                await progress_callback.update(
                    session_id=session_id,
                    status="running",
                    progress=progress,
                    message=f"Completed action {current_action.action_id}"
                )
            
            # Complete session if all actions done
            if session.current_action_index >= len(session.actions):
                session.complete()
                await progress_callback.update(
                    session_id=session_id,
                    status="completed",
                    progress=100.0,
                    message="All automation actions completed successfully"
                )
            
        except Exception as e:
            session.fail(str(e))
            await progress_callback.update(
                session_id=session_id,
                status="failed",
                progress=session.get_progress_percentage(),
                message=f"Session failed: {str(e)}"
            )
        
        finally:
            # Clean up browser resources
            await self.browser_manager.cleanup_session(session_id)
    
    async def pause_session(self, session_id: str) -> None:
        """Pause an automation session"""
        if session_id not in self.active_sessions:
            raise SessionNotFoundError(f"Session not found: {session_id}")
        
        session = self.active_sessions[session_id]
        session.pause()
        
        progress_callback = self.progress_callbacks[session_id]
        await progress_callback.update(
            session_id=session_id,
            status="paused",
            progress=session.get_progress_percentage(),
            message="Session paused by user"
        )
    
    async def resume_session(self, session_id: str) -> None:
        """Resume an automation session"""
        if session_id not in self.active_sessions:
            raise SessionNotFoundError(f"Session not found: {session_id}")
        
        session = self.active_sessions[session_id]
        session.resume()
        
        progress_callback = self.progress_callbacks[session_id]
        await progress_callback.update(
            session_id=session_id,
            status="resumed",
            progress=session.get_progress_percentage(),
            message="Session resumed by user"
        )
    
    async def cancel_session(self, session_id: str) -> None:
        """Cancel an automation session"""
        if session_id not in self.active_sessions:
            raise SessionNotFoundError(f"Session not found: {session_id}")
        
        session = self.active_sessions[session_id]
        session.cancel()
        
        progress_callback = self.progress_callbacks[session_id]
        await progress_callback.update(
            session_id=session_id,
            status="cancelled",
            progress=session.get_progress_percentage(),
            message="Session cancelled by user"
        )
        
        # Clean up resources
        await self.browser_manager.cleanup_session(session_id)
        
        # Remove from active sessions
        del self.active_sessions[session_id]
        del self.progress_callbacks[session_id]
    
    def get_session(self, session_id: str) -> Optional[AutomationSession]:
        """Get session by ID"""
        return self.active_sessions.get(session_id)
    
    def get_session_status(self, session_id: str) -> Dict[str, Any]:
        """Get session status and progress"""
        if session_id not in self.active_sessions:
            return {"error": "Session not found"}
        
        session = self.active_sessions[session_id]
        return {
            "session_id": session_id,
            "status": session.status.value,
            "progress": session.get_progress_percentage(),
            "current_action": session.current_action_index,
            "total_actions": len(session.actions),
            "metrics": session.metrics.to_dict(),
            "errors": session.error_messages,
            "created_at": session.created_at.isoformat(),
            "started_at": session.started_at.isoformat() if session.started_at else None,
            "last_activity": session.last_activity_at.isoformat() if session.last_activity_at else None
        }
    
    def add_websocket_client(self, session_id: str, websocket_client) -> None:
        """Add WebSocket client for real-time updates"""
        if session_id in self.progress_callbacks:
            self.progress_callbacks[session_id].add_websocket_client(websocket_client)
    
    def remove_websocket_client(self, session_id: str, websocket_client) -> None:
        """Remove WebSocket client"""
        if session_id in self.progress_callbacks:
            self.progress_callbacks[session_id].remove_websocket_client(websocket_client)
    
    async def cleanup(self) -> None:
        """Clean up all resources"""
        await self.browser_manager.cleanup_all()
        self.active_sessions.clear()
        self.progress_callbacks.clear()


# Global service instance
automation_service = BrowserAutomationService()


if __name__ == "__main__":
    # Example usage
    async def test_automation_service():
        from models.automation_session import create_single_transaction_session
        
        # Create sample transaction
        sample_transaction = {
            "transaction_date": "01/12/2024",
            "transaction_type": "BUY",
            "isin": "US0378331005",
            "quantity": "100",
            "price": "150.25",
            "currency": "USD"
        }
        
        # Create session
        session = create_single_transaction_session(
            form_mapping_id="belgian_stock_transaction_v1",
            target_url="https://example.com/tax-form",
            transaction_data=sample_transaction
        )
        
        # Initialize service
        service = BrowserAutomationService()
        await service.initialize()
        
        # Register session
        session_id = await service.create_session(session)
        print(f"Created session: {session_id}")
        
        # Start automation
        try:
            await service.start_session(session_id)
            print("Automation completed")
        except Exception as e:
            print(f"Automation error: {e}")
        finally:
            await service.cleanup()
    
    # Run test
    asyncio.run(test_automation_service())