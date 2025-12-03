"""
Playwright browser automation manager for Belgian Tax Form Browser Automation.

Handles browser lifecycle, session management, Belgian tax site navigation,
and form interaction capabilities with constitutional compliance.
"""

import asyncio
import logging
import time
import uuid
from typing import Dict, Any, List, Optional, Callable, Tuple
from pathlib import Path
from contextlib import asynccontextmanager
import json

from playwright.async_api import (
    async_playwright, Browser, BrowserContext, Page, 
    Playwright, TimeoutError as PlaywrightTimeoutError
)

from ..config.settings import Config, BelgianTaxConfig
from ..models import AutomationSession, AuditEntry

logger = logging.getLogger(__name__)


class BrowserManager:
    """
    Manages Playwright browser instances for Belgian tax form automation.
    
    Provides secure browser lifecycle management, session tracking,
    and form interaction capabilities with audit logging.
    """
    
    def __init__(self, config: Config):
        """Initialize browser manager with configuration."""
        self.config = config
        self.belgian_tax_config = config.belgian_tax
        
        # Browser management
        self.playwright: Optional[Playwright] = None
        self.browser: Optional[Browser] = None
        self.contexts: Dict[str, BrowserContext] = {}
        self.pages: Dict[str, Page] = {}
        
        # Session tracking
        self.active_sessions: Dict[str, Dict[str, Any]] = {}
        self.session_audit_trail: Dict[str, List[Dict[str, Any]]] = {}
        
        # Security settings
        self.allowed_domains = self.belgian_tax_config.allowed_domains
        self.enable_ssl_verification = self.belgian_tax_config.enable_ssl_verification
        
        # Performance settings
        self.page_load_timeout = self.belgian_tax_config.page_load_timeout * 1000  # Convert to ms
        self.element_wait_timeout = self.belgian_tax_config.element_wait_timeout * 1000
        self.form_submission_delay = self.belgian_tax_config.form_submission_delay
    
    async def initialize(self) -> None:
        """Initialize Playwright browser instance."""
        try:
            self.playwright = await async_playwright().start()
            
            # Launch browser with security settings
            self.browser = await self.playwright.chromium.launch(
                headless=self.config.BROWSER_HEADLESS,
                args=[
                    '--no-sandbox',
                    '--disable-dev-shm-usage',
                    '--disable-gpu',
                    '--disable-web-security',  # Only for localhost usage
                    '--disable-features=VizDisplayCompositor',
                    '--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
                ],
                slow_mo=100 if not self.config.BROWSER_HEADLESS else 0,  # Slow down for debugging
                timeout=60000  # 60 second browser launch timeout
            )
            
            logger.info("Playwright browser initialized successfully")
            
        except Exception as e:
            logger.error(f"Failed to initialize browser: {e}")
            raise
    
    async def create_session(self, session_id: str, automation_config: Dict[str, Any]) -> str:
        """
        Create a new browser session with isolated context.
        
        Args:
            session_id: Unique session identifier
            automation_config: Session-specific automation configuration
            
        Returns:
            Browser session ID for tracking
        """
        try:
            if not self.browser:
                await self.initialize()
            
            browser_session_id = str(uuid.uuid4())
            
            # Create isolated browser context
            context = await self.browser.new_context(
                viewport={'width': 1920, 'height': 1080},
                user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
                java_script_enabled=True,
                ignore_https_errors=not self.enable_ssl_verification,
                accept_downloads=False,  # Security: prevent file downloads
                permissions=[],  # No special permissions
                extra_http_headers={
                    'Accept-Language': 'nl-BE,nl;q=0.9,fr-BE;q=0.8,fr;q=0.7,en;q=0.6'
                }
            )
            
            # Set up request interception for security
            await context.route("**/*", self._handle_request)
            
            # Create page
            page = await context.new_page()
            
            # Set timeouts
            page.set_default_timeout(self.page_load_timeout)
            page.set_default_navigation_timeout(self.page_load_timeout)
            
            # Store session data
            self.contexts[browser_session_id] = context
            self.pages[browser_session_id] = page
            self.active_sessions[browser_session_id] = {
                'session_id': session_id,
                'created_at': time.time(),
                'automation_config': automation_config,
                'current_url': None,
                'form_data': {},
                'status': 'CREATED'
            }
            self.session_audit_trail[browser_session_id] = []
            
            await self._audit_event(browser_session_id, 'SESSION_CREATED', {
                'session_id': session_id,
                'browser_session_id': browser_session_id,
                'config': automation_config
            })
            
            logger.info(f"Browser session created: {browser_session_id}")
            return browser_session_id
            
        except Exception as e:
            logger.error(f"Failed to create browser session: {e}")
            raise
    
    async def navigate_to_form(self, browser_session_id: str, form_type: str) -> Dict[str, Any]:
        """
        Navigate to Belgian tax form based on form type.
        
        Args:
            browser_session_id: Browser session identifier
            form_type: Type of tax form (income_tax, vat_return, etc.)
            
        Returns:
            Navigation result with page information
        """
        try:
            page = self.pages.get(browser_session_id)
            if not page:
                raise ValueError(f"Invalid browser session: {browser_session_id}")
            
            # Get form URL from configuration
            form_url = self._get_form_url(form_type)
            if not form_url:
                raise ValueError(f"Unknown form type: {form_type}")
            
            # Validate URL domain
            if not self._is_allowed_domain(form_url):
                raise ValueError(f"Domain not allowed: {form_url}")
            
            # Navigate to form
            await self._audit_event(browser_session_id, 'NAVIGATION_START', {
                'form_type': form_type,
                'target_url': form_url
            })
            
            response = await page.goto(form_url, wait_until='networkidle')
            
            if not response or not response.ok:
                raise RuntimeError(f"Failed to load form: HTTP {response.status if response else 'No response'}")
            
            # Update session status
            self.active_sessions[browser_session_id].update({
                'current_url': form_url,
                'form_type': form_type,
                'status': 'NAVIGATED'
            })
            
            # Wait for form to be ready
            await self._wait_for_form_ready(page)
            
            navigation_result = {
                'success': True,
                'url': form_url,
                'title': await page.title(),
                'form_type': form_type,
                'ready': True
            }
            
            await self._audit_event(browser_session_id, 'NAVIGATION_SUCCESS', navigation_result)
            
            logger.info(f"Successfully navigated to form: {form_type}")
            return navigation_result
            
        except Exception as e:
            await self._audit_event(browser_session_id, 'NAVIGATION_ERROR', {
                'form_type': form_type,
                'error': str(e)
            })
            logger.error(f"Navigation failed: {e}")
            raise
    
    async def fill_form_fields(self, browser_session_id: str, form_data: Dict[str, Any], 
                             field_mappings: Dict[str, Any]) -> Dict[str, Any]:
        """
        Fill form fields with provided data using field mappings.
        
        Args:
            browser_session_id: Browser session identifier
            form_data: Data to fill in the form
            field_mappings: Mapping of data fields to form selectors
            
        Returns:
            Fill operation result with success/failure details
        """
        try:
            page = self.pages.get(browser_session_id)
            if not page:
                raise ValueError(f"Invalid browser session: {browser_session_id}")
            
            filled_fields = []
            failed_fields = []
            
            await self._audit_event(browser_session_id, 'FORM_FILL_START', {
                'field_count': len(form_data),
                'mappings_count': len(field_mappings)
            })
            
            # Fill each field based on mappings
            for field_name, field_value in form_data.items():
                if field_name not in field_mappings:
                    logger.warning(f"No mapping found for field: {field_name}")
                    failed_fields.append({'field': field_name, 'error': 'No mapping found'})
                    continue
                
                try:
                    mapping = field_mappings[field_name]
                    selector = mapping.get('selector')
                    field_type = mapping.get('type', 'text')
                    
                    if not selector:
                        raise ValueError(f"No selector defined for field: {field_name}")
                    
                    # Wait for field to be available
                    await page.wait_for_selector(selector, timeout=self.element_wait_timeout)
                    
                    # Fill field based on type
                    if field_type == 'text':
                        await page.fill(selector, str(field_value))
                    elif field_type == 'select':
                        await page.select_option(selector, value=str(field_value))
                    elif field_type == 'checkbox':
                        if field_value:
                            await page.check(selector)
                        else:
                            await page.uncheck(selector)
                    elif field_type == 'radio':
                        await page.click(f"{selector}[value='{field_value}']")
                    else:
                        raise ValueError(f"Unsupported field type: {field_type}")
                    
                    filled_fields.append({
                        'field': field_name,
                        'type': field_type,
                        'selector': selector
                    })
                    
                    # Small delay between field fills
                    await asyncio.sleep(0.1)
                    
                except Exception as field_error:
                    logger.error(f"Failed to fill field {field_name}: {field_error}")
                    failed_fields.append({
                        'field': field_name,
                        'error': str(field_error)
                    })
            
            # Update session with form data
            self.active_sessions[browser_session_id]['form_data'] = form_data
            self.active_sessions[browser_session_id]['status'] = 'FORM_FILLED'
            
            result = {
                'success': len(failed_fields) == 0,
                'filled_fields': len(filled_fields),
                'failed_fields': len(failed_fields),
                'filled_details': filled_fields,
                'failed_details': failed_fields
            }
            
            await self._audit_event(browser_session_id, 'FORM_FILL_COMPLETE', result)
            
            logger.info(f"Form filling complete: {len(filled_fields)} filled, {len(failed_fields)} failed")
            return result
            
        except Exception as e:
            await self._audit_event(browser_session_id, 'FORM_FILL_ERROR', {'error': str(e)})
            logger.error(f"Form filling failed: {e}")
            raise
    
    async def validate_form(self, browser_session_id: str) -> Dict[str, Any]:
        """
        Validate form data before submission.
        
        Args:
            browser_session_id: Browser session identifier
            
        Returns:
            Validation result with errors and warnings
        """
        try:
            page = self.pages.get(browser_session_id)
            if not page:
                raise ValueError(f"Invalid browser session: {browser_session_id}")
            
            await self._audit_event(browser_session_id, 'FORM_VALIDATION_START', {})
            
            # Check for client-side validation errors
            validation_errors = []
            validation_warnings = []
            
            # Look for common error indicators
            error_selectors = [
                '.error', '.validation-error', '.field-error',
                '[class*="error"]', '[class*="invalid"]',
                '.alert-danger', '.text-danger'
            ]
            
            for selector in error_selectors:
                try:
                    error_elements = await page.query_selector_all(selector)
                    for element in error_elements:
                        error_text = await element.text_content()
                        if error_text and error_text.strip():
                            validation_errors.append({
                                'selector': selector,
                                'message': error_text.strip()
                            })
                except Exception:
                    continue  # Ignore selector errors
            
            # Check for required field warnings
            required_selectors = [
                'input[required]:invalid',
                'select[required]:invalid',
                'textarea[required]:invalid'
            ]
            
            for selector in required_selectors:
                try:
                    invalid_elements = await page.query_selector_all(selector)
                    for element in invalid_elements:
                        field_name = await element.get_attribute('name') or await element.get_attribute('id')
                        validation_warnings.append({
                            'field': field_name or 'unknown',
                            'message': 'Required field appears to be invalid'
                        })
                except Exception:
                    continue
            
            result = {
                'valid': len(validation_errors) == 0,
                'errors': validation_errors,
                'warnings': validation_warnings,
                'error_count': len(validation_errors),
                'warning_count': len(validation_warnings)
            }
            
            await self._audit_event(browser_session_id, 'FORM_VALIDATION_COMPLETE', result)
            
            logger.info(f"Form validation complete: {len(validation_errors)} errors, {len(validation_warnings)} warnings")
            return result
            
        except Exception as e:
            await self._audit_event(browser_session_id, 'FORM_VALIDATION_ERROR', {'error': str(e)})
            logger.error(f"Form validation failed: {e}")
            raise
    
    async def take_screenshot(self, browser_session_id: str, filename: Optional[str] = None) -> str:
        """
        Take screenshot of current page for audit trail.
        
        Args:
            browser_session_id: Browser session identifier
            filename: Optional custom filename
            
        Returns:
            Screenshot file path
        """
        try:
            page = self.pages.get(browser_session_id)
            if not page:
                raise ValueError(f"Invalid browser session: {browser_session_id}")
            
            if not filename:
                timestamp = int(time.time())
                filename = f"screenshot_{browser_session_id}_{timestamp}.png"
            
            screenshot_path = Path("data/screenshots") / filename
            screenshot_path.parent.mkdir(parents=True, exist_ok=True)
            
            await page.screenshot(path=str(screenshot_path), full_page=True)
            
            await self._audit_event(browser_session_id, 'SCREENSHOT_TAKEN', {
                'filename': filename,
                'path': str(screenshot_path)
            })
            
            logger.info(f"Screenshot saved: {filename}")
            return str(screenshot_path)
            
        except Exception as e:
            logger.error(f"Failed to take screenshot: {e}")
            raise
    
    async def close_session(self, browser_session_id: str) -> None:
        """Close browser session and cleanup resources."""
        try:
            await self._audit_event(browser_session_id, 'SESSION_CLOSE_START', {})
            
            # Close page and context
            if browser_session_id in self.pages:
                await self.pages[browser_session_id].close()
                del self.pages[browser_session_id]
            
            if browser_session_id in self.contexts:
                await self.contexts[browser_session_id].close()
                del self.contexts[browser_session_id]
            
            # Update session status
            if browser_session_id in self.active_sessions:
                self.active_sessions[browser_session_id]['status'] = 'CLOSED'
                self.active_sessions[browser_session_id]['closed_at'] = time.time()
            
            await self._audit_event(browser_session_id, 'SESSION_CLOSED', {})
            
            logger.info(f"Browser session closed: {browser_session_id}")
            
        except Exception as e:
            logger.error(f"Error closing session: {e}")
    
    async def cleanup(self) -> None:
        """Cleanup all browser resources."""
        try:
            # Close all active sessions
            for browser_session_id in list(self.active_sessions.keys()):
                await self.close_session(browser_session_id)
            
            # Close browser
            if self.browser:
                await self.browser.close()
            
            # Stop playwright
            if self.playwright:
                await self.playwright.stop()
            
            logger.info("Browser manager cleanup complete")
            
        except Exception as e:
            logger.error(f"Error during cleanup: {e}")
    
    async def _handle_request(self, route, request) -> None:
        """Handle and filter requests for security."""
        url = request.url
        
        # Block requests to non-allowed domains
        if not self._is_allowed_domain(url):
            logger.warning(f"Blocked request to non-allowed domain: {url}")
            await route.abort()
            return
        
        # Block certain resource types for security
        if request.resource_type in ['image', 'media', 'font', 'websocket']:
            await route.abort()
            return
        
        # Continue with allowed requests
        await route.continue_()
    
    async def _wait_for_form_ready(self, page: Page) -> None:
        """Wait for form to be ready for interaction."""
        try:
            # Wait for common form indicators
            await page.wait_for_selector('form, input, select, textarea', timeout=self.element_wait_timeout)
            
            # Wait for any loading indicators to disappear
            loading_selectors = ['.loading', '.spinner', '[class*="loading"]', '[class*="spinner"]']
            for selector in loading_selectors:
                try:
                    await page.wait_for_selector(selector, state='detached', timeout=5000)
                except PlaywrightTimeoutError:
                    pass  # Loading indicator might not exist
            
            # Additional wait for JavaScript to settle
            await asyncio.sleep(2)
            
        except PlaywrightTimeoutError:
            logger.warning("Form readiness check timed out")
    
    def _get_form_url(self, form_type: str) -> Optional[str]:
        """Get URL for specific form type."""
        form_urls = {
            'income_tax': f"{self.belgian_tax_config.tax_authority_base_url}/nl/particulier/belastingaangifte",
            'vat_return': f"{self.belgian_tax_config.tax_authority_base_url}/nl/onderneming/btw",
            'corporate_tax': f"{self.belgian_tax_config.tax_authority_base_url}/nl/onderneming/vennootschapsbelasting"
        }
        return form_urls.get(form_type)
    
    def _is_allowed_domain(self, url: str) -> bool:
        """Check if URL domain is allowed."""
        from urllib.parse import urlparse
        
        try:
            parsed = urlparse(url)
            domain = parsed.netloc.lower()
            
            # Check against allowed domains
            for allowed in self.allowed_domains:
                if domain == allowed.lower() or domain.endswith(f'.{allowed.lower()}'):
                    return True
            
            return False
            
        except Exception:
            return False
    
    async def _audit_event(self, browser_session_id: str, event_type: str, 
                          event_data: Dict[str, Any]) -> None:
        """Log audit event for session."""
        audit_entry = {
            'timestamp': time.time(),
            'event_type': event_type,
            'browser_session_id': browser_session_id,
            'data': event_data
        }
        
        if browser_session_id in self.session_audit_trail:
            self.session_audit_trail[browser_session_id].append(audit_entry)
        
        logger.info(f"Audit event: {event_type} for session {browser_session_id}")
    
    def get_session_status(self, browser_session_id: str) -> Optional[Dict[str, Any]]:
        """Get current status of browser session."""
        return self.active_sessions.get(browser_session_id)
    
    def get_session_audit_trail(self, browser_session_id: str) -> List[Dict[str, Any]]:
        """Get audit trail for browser session."""
        return self.session_audit_trail.get(browser_session_id, [])


# Context manager for browser session lifecycle
@asynccontextmanager
async def browser_session(config: Config, session_id: str, automation_config: Dict[str, Any]):
    """Context manager for automatic browser session lifecycle management."""
    browser_manager = BrowserManager(config)
    browser_session_id = None
    
    try:
        await browser_manager.initialize()
        browser_session_id = await browser_manager.create_session(session_id, automation_config)
        yield browser_manager, browser_session_id
    finally:
        if browser_session_id:
            await browser_manager.close_session(browser_session_id)
        await browser_manager.cleanup()