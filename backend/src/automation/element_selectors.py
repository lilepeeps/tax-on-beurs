"""
Element Selectors - Advanced Element Selection with Fallback Strategies

This module provides robust element selection capabilities for browser automation
with multiple fallback strategies, smart element finding, and Playwright 
element interaction patterns optimized for Belgian tax forms.
"""

import re
import asyncio
from typing import Dict, List, Optional, Any, Tuple, Union
from dataclasses import dataclass
from enum import Enum
from datetime import datetime

try:
    from playwright.async_api import Page, ElementHandle, Locator, TimeoutError as PlaywrightTimeoutError
    PLAYWRIGHT_AVAILABLE = True
except ImportError:
    PLAYWRIGHT_AVAILABLE = False


class ElementNotFoundError(Exception):
    """Raised when element cannot be found after all strategies"""
    pass


class ElementInteractionError(Exception):
    """Raised when element interaction fails"""
    pass


class SelectionStrategy(Enum):
    """Element selection strategies"""
    DIRECT = "direct"           # Use provided selector directly
    FUZZY_TEXT = "fuzzy_text"   # Find by partial text match
    LABEL_ASSOCIATION = "label_association"  # Find input by associated label
    PROXIMITY = "proximity"     # Find element near another element
    ATTRIBUTE_PATTERN = "attribute_pattern"  # Find by attribute patterns
    VISUAL_CUES = "visual_cues" # Find by visual characteristics
    FALLBACK_CHAIN = "fallback_chain"  # Try multiple strategies in sequence


@dataclass
class SelectionResult:
    """Result of element selection attempt"""
    element: Optional[ElementHandle] = None
    locator: Optional[Locator] = None
    strategy_used: Optional[SelectionStrategy] = None
    selector_used: Optional[str] = None
    success: bool = False
    error_message: Optional[str] = None
    attempts: int = 0
    duration_ms: int = 0
    
    def __post_init__(self):
        self.success = self.element is not None or self.locator is not None


@dataclass 
class ElementInteractionConfig:
    """Configuration for element interactions"""
    wait_timeout: int = 10000
    retry_count: int = 3
    retry_delay: int = 500
    scroll_into_view: bool = True
    wait_for_stable: bool = True
    clear_before_fill: bool = True
    verify_after_fill: bool = True
    take_screenshot: bool = False
    force_click: bool = False


class SmartElementSelector:
    """Advanced element selector with multiple strategies and fallbacks"""
    
    def __init__(self, page: Page, config: Optional[ElementInteractionConfig] = None):
        self.page = page
        self.config = config or ElementInteractionConfig()
        self.selection_cache: Dict[str, SelectionResult] = {}
        self.interaction_stats: Dict[str, int] = {}
    
    async def find_element(self, selectors: List[str], 
                          field_name: Optional[str] = None,
                          strategies: List[SelectionStrategy] = None) -> SelectionResult:
        """Find element using multiple strategies and selectors"""
        start_time = datetime.now()
        
        if strategies is None:
            strategies = [
                SelectionStrategy.DIRECT,
                SelectionStrategy.FUZZY_TEXT,
                SelectionStrategy.LABEL_ASSOCIATION,
                SelectionStrategy.ATTRIBUTE_PATTERN,
                SelectionStrategy.PROXIMITY
            ]
        
        result = SelectionResult()
        
        # Check cache first
        cache_key = f"{field_name}:{':'.join(selectors)}"
        if cache_key in self.selection_cache:
            cached_result = self.selection_cache[cache_key]
            # Verify cached element is still valid
            if cached_result.element:
                try:
                    is_attached = await cached_result.element.is_visible()
                    if is_attached:
                        return cached_result
                except:
                    # Element no longer valid, remove from cache
                    del self.selection_cache[cache_key]
        
        # Try each strategy
        for strategy in strategies:
            try:
                if strategy == SelectionStrategy.DIRECT:
                    strategy_result = await self._try_direct_selection(selectors)
                elif strategy == SelectionStrategy.FUZZY_TEXT:
                    strategy_result = await self._try_fuzzy_text_selection(field_name, selectors)
                elif strategy == SelectionStrategy.LABEL_ASSOCIATION:
                    strategy_result = await self._try_label_association(field_name, selectors)
                elif strategy == SelectionStrategy.ATTRIBUTE_PATTERN:
                    strategy_result = await self._try_attribute_pattern(field_name, selectors)
                elif strategy == SelectionStrategy.PROXIMITY:
                    strategy_result = await self._try_proximity_selection(field_name, selectors)
                else:
                    continue
                
                if strategy_result.success:
                    result = strategy_result
                    result.strategy_used = strategy
                    break
                    
            except Exception as e:
                result.error_message = f"Strategy {strategy.value} failed: {str(e)}"
                continue
        
        # Calculate duration
        end_time = datetime.now()
        result.duration_ms = int((end_time - start_time).total_seconds() * 1000)
        
        # Cache successful results
        if result.success:
            self.selection_cache[cache_key] = result
        
        return result
    
    async def _try_direct_selection(self, selectors: List[str]) -> SelectionResult:
        """Try direct selector matching"""
        result = SelectionResult()
        
        for selector in selectors:
            try:
                # Try as locator first (more flexible)
                locator = self.page.locator(selector)
                count = await locator.count()
                
                if count > 0:
                    # Get first visible element
                    for i in range(count):
                        element_locator = locator.nth(i)
                        if await element_locator.is_visible():
                            result.locator = element_locator
                            result.selector_used = selector
                            result.success = True
                            return result
                
                # Fallback to element handle
                element = await self.page.wait_for_selector(
                    selector, 
                    timeout=self.config.wait_timeout,
                    state='attached'
                )
                
                if element and await element.is_visible():
                    result.element = element
                    result.selector_used = selector
                    result.success = True
                    return result
                    
            except PlaywrightTimeoutError:
                continue
            except Exception as e:
                result.error_message = f"Direct selection error: {str(e)}"
                continue
        
        return result
    
    async def _try_fuzzy_text_selection(self, field_name: Optional[str], 
                                       selectors: List[str]) -> SelectionResult:
        """Try finding elements by fuzzy text matching"""
        result = SelectionResult()
        
        if not field_name:
            return result
        
        # Generate text variations
        text_variations = self._generate_text_variations(field_name)
        
        for text in text_variations:
            try:
                # Try different element types that might contain the text
                element_patterns = [
                    f"input:near(text='{text}')",
                    f"select:near(text='{text}')",
                    f"textarea:near(text='{text}')",
                    f"label:has-text('{text}') >> input",
                    f"*:has-text('{text}') >> input",
                    f"[aria-label*='{text}']",
                    f"[placeholder*='{text}']",
                    f"[title*='{text}']"
                ]
                
                for pattern in element_patterns:
                    try:
                        locator = self.page.locator(pattern)
                        if await locator.count() > 0:
                            first_visible = locator.first
                            if await first_visible.is_visible():
                                result.locator = first_visible
                                result.selector_used = pattern
                                result.success = True
                                return result
                    except:
                        continue
                        
            except Exception:
                continue
        
        return result
    
    async def _try_label_association(self, field_name: Optional[str], 
                                   selectors: List[str]) -> SelectionResult:
        """Try finding input by associated label"""
        result = SelectionResult()
        
        if not field_name:
            return result
        
        text_variations = self._generate_text_variations(field_name)
        
        for text in text_variations:
            try:
                # Find label and get associated input
                label_selectors = [
                    f"label:has-text('{text}')",
                    f"label[for] >> text='{text}'",
                    f"*:has-text('{text}'):not(input):not(select):not(textarea)"
                ]
                
                for label_selector in label_selectors:
                    try:
                        label_locator = self.page.locator(label_selector)
                        if await label_locator.count() > 0:
                            # Try to find associated input
                            for_attr = await label_locator.first.get_attribute('for')
                            if for_attr:
                                input_locator = self.page.locator(f"#{for_attr}")
                                if await input_locator.is_visible():
                                    result.locator = input_locator
                                    result.selector_used = f"label association: {label_selector} -> #{for_attr}"
                                    result.success = True
                                    return result
                            
                            # Try to find nested input
                            nested_input = label_locator.locator("input, select, textarea").first
                            if await nested_input.count() > 0 and await nested_input.is_visible():
                                result.locator = nested_input
                                result.selector_used = f"nested input in: {label_selector}"
                                result.success = True
                                return result
                            
                            # Try to find following input
                            following_input = label_locator.locator("+ input, + select, + textarea")
                            if await following_input.count() > 0 and await following_input.is_visible():
                                result.locator = following_input
                                result.selector_used = f"following input after: {label_selector}"
                                result.success = True
                                return result
                    except:
                        continue
            except:
                continue
        
        return result
    
    async def _try_attribute_pattern(self, field_name: Optional[str], 
                                   selectors: List[str]) -> SelectionResult:
        """Try finding elements by attribute patterns"""
        result = SelectionResult()
        
        if not field_name:
            return result
        
        # Generate attribute patterns
        field_variations = self._generate_field_variations(field_name)
        
        attribute_patterns = []
        for variation in field_variations:
            attribute_patterns.extend([
                f"[name*='{variation}']",
                f"[id*='{variation}']",
                f"[data-field*='{variation}']",
                f"[data-name*='{variation}']",
                f"[class*='{variation}']",
                f"[aria-label*='{variation}']",
                f"[placeholder*='{variation}']"
            ])
        
        for pattern in attribute_patterns:
            try:
                locator = self.page.locator(pattern)
                if await locator.count() > 0:
                    # Find first visible input-type element
                    for i in range(await locator.count()):
                        element_locator = locator.nth(i)
                        if await element_locator.is_visible():
                            tag_name = await element_locator.evaluate("el => el.tagName.toLowerCase()")
                            if tag_name in ['input', 'select', 'textarea']:
                                result.locator = element_locator
                                result.selector_used = pattern
                                result.success = True
                                return result
            except:
                continue
        
        return result
    
    async def _try_proximity_selection(self, field_name: Optional[str], 
                                     selectors: List[str]) -> SelectionResult:
        """Try finding elements near other elements with similar text"""
        result = SelectionResult()
        
        if not field_name:
            return result
        
        text_variations = self._generate_text_variations(field_name)
        
        for text in text_variations:
            try:
                # Find elements containing the text
                text_elements = self.page.locator(f"*:has-text('{text}'):not(input):not(select):not(textarea)")
                
                if await text_elements.count() > 0:
                    # Look for input elements near the text
                    proximity_patterns = [
                        "input, select, textarea",  # Any input in same container
                        "~ input, ~ select, ~ textarea",  # Following siblings
                        "+ input, + select, + textarea",  # Next sibling
                        "input + *, select + *, textarea + *"  # Previous sibling
                    ]
                    
                    for i in range(await text_elements.count()):
                        text_element = text_elements.nth(i)
                        
                        for pattern in proximity_patterns:
                            try:
                                nearby_input = text_element.locator(pattern).first
                                if await nearby_input.count() > 0 and await nearby_input.is_visible():
                                    result.locator = nearby_input
                                    result.selector_used = f"proximity: near '{text}' using {pattern}"
                                    result.success = True
                                    return result
                            except:
                                continue
            except:
                continue
        
        return result
    
    def _generate_text_variations(self, field_name: str) -> List[str]:
        """Generate text variations for fuzzy matching"""
        variations = [field_name]
        
        # Add common transformations
        variations.extend([
            field_name.lower(),
            field_name.upper(),
            field_name.title(),
            field_name.replace('_', ' '),
            field_name.replace('-', ' '),
            field_name.replace('_', '-'),
            field_name.replace('-', '_')
        ])
        
        # Add Belgian-specific translations
        belgian_translations = {
            'transaction_date': ['Transaction Date', 'Date de Transaction', 'Datum Transactie', 'Date', 'Datum'],
            'transaction_type': ['Transaction Type', 'Type de Transaction', 'Type Transactie', 'Type'],
            'isin': ['ISIN', 'ISIN Code', 'Code ISIN', 'Security Code'],
            'quantity': ['Quantity', 'Quantité', 'Aantal', 'Qty', 'Shares'],
            'price': ['Price', 'Prix', 'Prijs', 'Unit Price', 'Share Price'],
            'currency': ['Currency', 'Devise', 'Munt', 'Curr'],
            'broker': ['Broker', 'Courtier', 'Makelaar', 'Intermediary'],
            'exchange': ['Exchange', 'Bourse', 'Beurs', 'Market']
        }
        
        if field_name in belgian_translations:
            variations.extend(belgian_translations[field_name])
        
        # Remove duplicates and return
        return list(set(variations))
    
    def _generate_field_variations(self, field_name: str) -> List[str]:
        """Generate field name variations for attribute matching"""
        variations = [field_name]
        
        # Add common programming conventions
        variations.extend([
            field_name.lower(),
            field_name.upper(),
            re.sub(r'_([a-z])', r'\1', field_name),  # camelCase
            re.sub(r'_', '', field_name),  # Remove underscores
            re.sub(r'_', '-', field_name),  # kebab-case
        ])
        
        # Add abbreviated forms
        if 'transaction' in field_name:
            variations.append(field_name.replace('transaction', 'txn'))
            variations.append(field_name.replace('transaction', 'trans'))
        
        return list(set(variations))
    
    async def interact_with_element(self, element_result: SelectionResult, 
                                  action: str, value: Optional[str] = None,
                                  options: Dict[str, Any] = None) -> bool:
        """Interact with an element using the specified action"""
        if not element_result.success:
            raise ElementNotFoundError("No element found to interact with")
        
        options = options or {}
        element = element_result.locator or element_result.element
        
        try:
            # Scroll element into view if needed
            if self.config.scroll_into_view:
                await element.scroll_into_view_if_needed()
            
            # Wait for element to be stable
            if self.config.wait_for_stable:
                await element.wait_for(state='stable', timeout=2000)
            
            # Perform the action
            if action == 'fill':
                if not value:
                    raise ElementInteractionError("Value required for fill action")
                
                # Clear field if configured
                if self.config.clear_before_fill:
                    await element.clear()
                
                # Fill the field
                await element.fill(value)
                
                # Verify the value if configured
                if self.config.verify_after_fill:
                    actual_value = await element.input_value()
                    if actual_value != value:
                        # Try typing instead of filling
                        await element.clear()
                        await element.type(value, delay=50)
                        
                        # Check again
                        actual_value = await element.input_value()
                        if actual_value != value:
                            raise ElementInteractionError(f"Value mismatch: expected '{value}', got '{actual_value}'")
            
            elif action == 'click':
                if self.config.force_click:
                    await element.click(force=True)
                else:
                    await element.click()
            
            elif action == 'select':
                if not value:
                    raise ElementInteractionError("Value required for select action")
                
                # Try different selection methods
                try:
                    await element.select_option(value=value)
                except:
                    try:
                        await element.select_option(label=value)
                    except:
                        await element.select_option(index=int(value) if value.isdigit() else 0)
            
            elif action == 'check':
                await element.check()
            
            elif action == 'uncheck':
                await element.uncheck()
            
            elif action == 'hover':
                await element.hover()
            
            elif action == 'focus':
                await element.focus()
            
            elif action == 'blur':
                await element.blur()
            
            else:
                raise ElementInteractionError(f"Unsupported action: {action}")
            
            # Take screenshot if configured
            if self.config.take_screenshot:
                await self._take_element_screenshot(element, action)
            
            return True
            
        except Exception as e:
            raise ElementInteractionError(f"Failed to {action} element: {str(e)}")
    
    async def _take_element_screenshot(self, element, action: str) -> str:
        """Take screenshot of element interaction"""
        try:
            import os
            os.makedirs("screenshots/elements", exist_ok=True)
            
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"element_{action}_{timestamp}.png"
            filepath = os.path.join("screenshots/elements", filename)
            
            await element.screenshot(path=filepath)
            return filepath
        except:
            return ""
    
    def get_interaction_stats(self) -> Dict[str, Any]:
        """Get statistics about element interactions"""
        return {
            'cache_size': len(self.selection_cache),
            'interaction_counts': self.interaction_stats.copy(),
            'total_interactions': sum(self.interaction_stats.values())
        }
    
    def clear_cache(self) -> None:
        """Clear the element selection cache"""
        self.selection_cache.clear()


class BelgianFormElementSelector(SmartElementSelector):
    """Specialized element selector for Belgian tax forms"""
    
    def __init__(self, page: Page, config: Optional[ElementInteractionConfig] = None):
        super().__init__(page, config)
        
        # Belgian form specific patterns
        self.belgian_patterns = {
            'transaction_date': [
                '#date-transaction', '[name="dateTransaction"]', '[data-field="date"]',
                'input[type="date"]', '.date-field input', '#transactionDate'
            ],
            'transaction_type': [
                '#transaction-type', '[name="transactionType"]', 'select[data-field="type"]',
                '.transaction-type select', '#typeTransaction'
            ],
            'isin': [
                '#isin', '#isin-code', '[name="isin"]', '[data-field="isin"]',
                '.isin-field input', '#securityCode', '[placeholder*="ISIN"]'
            ],
            'quantity': [
                '#quantity', '#shares', '[name="quantity"]', '[name="shares"]',
                'input[type="number"][data-field="qty"]', '.quantity-field input'
            ],
            'price': [
                '#price', '#unit-price', '[name="price"]', '[name="unitPrice"]',
                'input[type="number"][data-field="price"]', '.price-field input'
            ],
            'currency': [
                '#currency', '#currency-code', '[name="currency"]', 'select[data-field="currency"]',
                '.currency-field select', '#devise'
            ],
            'broker': [
                '#broker', '#intermediary', '[name="broker"]', '[data-field="broker"]',
                '.broker-field input', '.intermediary-field input'
            ],
            'exchange': [
                '#exchange', '#market', '[name="exchange"]', '[data-field="exchange"]',
                '.exchange-field input', '.market-field input'
            ]
        }
    
    async def find_belgian_form_element(self, field_name: str) -> SelectionResult:
        """Find element using Belgian form specific patterns"""
        
        # Get Belgian-specific selectors
        selectors = self.belgian_patterns.get(field_name, [])
        
        # Add common fallbacks
        selectors.extend([
            f'[name="{field_name}"]',
            f'#{field_name}',
            f'[data-field="{field_name}"]',
            f'[id*="{field_name}"]',
            f'[name*="{field_name}"]'
        ])
        
        # Use Belgian-specific strategies
        strategies = [
            SelectionStrategy.DIRECT,
            SelectionStrategy.LABEL_ASSOCIATION,
            SelectionStrategy.FUZZY_TEXT,
            SelectionStrategy.ATTRIBUTE_PATTERN,
            SelectionStrategy.PROXIMITY
        ]
        
        return await self.find_element(selectors, field_name, strategies)
    
    async def fill_belgian_form_field(self, field_name: str, value: str,
                                    belgian_formatting: bool = True) -> bool:
        """Fill a Belgian form field with proper formatting"""
        
        # Find the element
        element_result = await self.find_belgian_form_element(field_name)
        
        if not element_result.success:
            raise ElementNotFoundError(f"Could not find Belgian form field: {field_name}")
        
        # Apply Belgian formatting if needed
        formatted_value = value
        if belgian_formatting:
            formatted_value = self._apply_belgian_formatting(field_name, value)
        
        # Fill the field
        return await self.interact_with_element(
            element_result, 'fill', formatted_value
        )
    
    def _apply_belgian_formatting(self, field_name: str, value: str) -> str:
        """Apply Belgian-specific formatting to field values"""
        
        # Date formatting (DD/MM/YYYY)
        if 'date' in field_name:
            # Convert various date formats to DD/MM/YYYY
            date_patterns = [
                (r'(\d{4})-(\d{2})-(\d{2})', r'\3/\2/\1'),  # YYYY-MM-DD -> DD/MM/YYYY
                (r'(\d{2})-(\d{2})-(\d{4})', r'\1/\2/\3'),  # DD-MM-YYYY -> DD/MM/YYYY
                (r'(\d{2})\.(\d{2})\.(\d{4})', r'\1/\2/\3') # DD.MM.YYYY -> DD/MM/YYYY
            ]
            
            for pattern, replacement in date_patterns:
                if re.match(pattern, value):
                    return re.sub(pattern, replacement, value)
        
        # Currency formatting (European style with comma as decimal separator)
        if field_name in ['price', 'amount', 'fees'] and '.' in value:
            # Convert decimal point to comma
            return value.replace('.', ',')
        
        # Quantity formatting (European thousands separator)
        if field_name == 'quantity' and len(value) > 3:
            try:
                num = int(value)
                return f"{num:,}".replace(',', '.')
            except:
                pass
        
        return value


# Helper function to create configured selector
def create_belgian_form_selector(page: Page, 
                                headless: bool = False,
                                take_screenshots: bool = True) -> BelgianFormElementSelector:
    """Create a configured Belgian form element selector"""
    
    config = ElementInteractionConfig(
        wait_timeout=15000,  # Longer timeout for Belgian government sites
        retry_count=3,
        retry_delay=1000,
        scroll_into_view=True,
        wait_for_stable=True,
        clear_before_fill=True,
        verify_after_fill=True,
        take_screenshot=take_screenshots and not headless,
        force_click=False
    )
    
    return BelgianFormElementSelector(page, config)


if __name__ == "__main__":
    # Example usage (requires Playwright page instance)
    async def test_element_selector():
        from playwright.async_api import async_playwright
        
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=False)
            page = await browser.new_page()
            
            # Create Belgian form selector
            selector = create_belgian_form_selector(page, headless=False)
            
            # Navigate to a test form
            await page.goto("https://example.com/tax-form")
            
            # Find and fill form fields
            try:
                await selector.fill_belgian_form_field('transaction_date', '01/12/2024')
                await selector.fill_belgian_form_field('isin', 'US0378331005')
                await selector.fill_belgian_form_field('quantity', '100')
                print("Form fields filled successfully!")
            except ElementNotFoundError as e:
                print(f"Element not found: {e}")
            except ElementInteractionError as e:
                print(f"Interaction failed: {e}")
            finally:
                await browser.close()
    
    # Uncomment to run test
    # asyncio.run(test_element_selector())