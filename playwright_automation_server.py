"""
Real-Time Playwright Automation Server
=====================================

This server provides a WebSocket interface for real-time browser automation
that can be controlled from the web control panel.

Run with: python playwright_automation_server.py
"""

import asyncio
import websockets
import json
import logging
from playwright.async_api import async_playwright, Browser, BrowserContext, Page
import time
from datetime import datetime
import threading
import queue
import os

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


class PlaywrightAutomationServer:
    def __init__(self):
        self.browser = None
        self.context = None
        self.source_page = None
        self.destination_page = None
        self.is_running = False
        self.current_status = "idle"
        self.connected_clients = set()
        
        # URLs
        self.source_url = "http://localhost:8081/frontend/test-pages/source-page.html"
        self.destination_url = "http://localhost:8081/frontend/test-pages/destination-page.html"
        
        # Create screenshots directory
        os.makedirs("screenshots", exist_ok=True)
    
    async def has_tax_form_fields(self, page):
        """Check if a page has tax-related form fields"""
        try:
            # Common tax form field patterns
            tax_field_selectors = [
                'input[name*="tax"]', 'input[id*="tax"]', 'input[class*="tax"]',
                'input[name*="isin"]', 'input[id*="isin"]', 'input[class*="isin"]',
                'input[name*="transaction"]', 'input[id*="transaction"]',
                'input[name*="company"]', 'input[id*="company"]',
                'input[name*="date"]', 'input[id*="date"]',
                'input[name*="quantity"]', 'input[id*="quantity"]',
                'input[name*="price"]', 'input[id*="price"]',
                'input[name*="broker"]', 'input[id*="broker"]',
                'select[name*="currency"]', 'select[id*="currency"]',
                'select[name*="type"]', 'select[id*="type"]',
                # Belgian specific
                'input[name*="belasting"]', 'input[id*="belasting"]',
                'input[name*="aangifte"]', 'input[id*="aangifte"]'
            ]
            
            # Check for form fields
            for selector in tax_field_selectors:
                elements = await page.locator(selector).count()
                if elements > 0:
                    return True
            
            # Check for specific text content that indicates tax forms
            tax_text_indicators = [
                'tax calculation', 'belasting berekening', 'aangifte',
                'transaction details', 'stock transaction', 'beurs transactie'
            ]
            
            page_content = await page.content()
            for indicator in tax_text_indicators:
                if indicator.lower() in page_content.lower():
                    return True
                    
            return False
        except Exception:
            return False
    
    async def start_browser(self, connect_to_existing=True):
        """Initialize Playwright browser - connect to existing or launch new"""
        try:
            self.playwright = await async_playwright().start()
            
            if connect_to_existing:
                try:
                    # Try to connect to existing Edge browser on debugging port 9222
                    self.browser = await self.playwright.chromium.connect_over_cdp("http://localhost:9222")
                    # Get all existing contexts
                    contexts = self.browser.contexts
                    if contexts:
                        # Use the first context that has pages
                        for context in contexts:
                            if context.pages:
                                self.context = context
                                logger.info(f"Connected to existing Edge browser context with {len(context.pages)} pages")
                                break
                        
                        # If no context has pages, use the first available context
                        if not self.context and contexts:
                            self.context = contexts[0]
                            logger.info("Connected to existing Edge browser context (no pages)")
                        
                        # If still no context, create a new one
                        if not self.context:
                            self.context = await self.browser.new_context(
                                viewport={'width': 1200, 'height': 800}
                            )
                            logger.info("Created new context in existing Edge browser")
                    else:
                        self.context = await self.browser.new_context(
                            viewport={'width': 1200, 'height': 800}
                        )
                        logger.info("Created new context in existing Edge browser")
                    
                    logger.info("Connected to existing Edge browser successfully")
                    return True
                except Exception as e:
                    logger.warning(f"Failed to connect to existing Edge browser: {e}")
                    logger.info("Falling back to launching new Edge browser...")
            
            # Fallback: Launch new Edge browser
            self.browser = await self.playwright.chromium.launch(
                headless=False,
                slow_mo=1000,  # 1 second delay for visibility
                channel='msedge',  # Use Microsoft Edge
                args=['--remote-debugging-port=9222']  # Enable remote debugging for future connections
            )
            self.context = await self.browser.new_context(
                viewport={'width': 1200, 'height': 800}
            )
            logger.info("New Edge browser started successfully")
            return True
            
        except Exception as e:
            logger.error(f"Failed to start Edge browser: {e}")
            return False
    
    async def stop_browser(self):
        """Close Playwright browser"""
        try:
            if self.browser:
                await self.browser.close()
                await self.playwright.stop()
                self.browser = None
                self.context = None
                self.source_page = None
                self.destination_page = None
            logger.info("Browser stopped")
        except Exception as e:
            logger.error(f"Error stopping browser: {e}")
    
    async def broadcast_status(self, status, step=None, data=None):
        """Broadcast status to all connected clients"""
        message = {
            "type": "status_update",
            "status": status,
            "timestamp": datetime.now().isoformat(),
            "step": step,
            "data": data
        }
        
        if self.connected_clients:
            disconnected = set()
            for client in self.connected_clients:
                try:
                    await client.send(json.dumps(message))
                except websockets.exceptions.ConnectionClosed:
                    disconnected.add(client)
            
            # Remove disconnected clients
            self.connected_clients -= disconnected
        
        logger.info(f"Status: {status}")
    
    async def setup_browser_windows(self, use_existing_tabs=True):
        """Set up source and destination browser windows - simplified for manual tab control"""
        try:
            await self.broadcast_status("🔧 Setting up browser windows...")
            
            if use_existing_tabs and self.context:
                pages = self.context.pages
                await self.broadcast_status(f"🔍 Found {len(pages)} open browser tabs")
                
                if len(pages) >= 2:
                    # Identify which tab is which by checking the URL/title
                    control_panel_page = None
                    destination_page = None
                    
                    for page in pages:
                        url = page.url
                        title = await page.title()
                        
                        if "control-panel.html" in url or "Control Panel" in title:
                            control_panel_page = page
                            await self.broadcast_status(f"📄 Found control panel: {title}")
                        elif "destination-page.html" in url or "Belgian Tax Form" in title:
                            destination_page = page
                            await self.broadcast_status(f"🎯 Found destination form: {title}")
                    
                    if control_panel_page and destination_page:
                        # Correctly assign source (control panel) and destination (form)
                        self.source_page = control_panel_page
                        self.destination_page = destination_page
                        
                        await self.broadcast_status("📄 Source: Control Panel (for data extraction)")
                        await self.broadcast_status("🎯 Destination: Belgian Tax Form (for data entry)")
                        
                        # Bring destination to front so user can see what will be filled
                        await self.destination_page.bring_to_front()
                        await self.broadcast_status("✅ Using your open tabs - destination brought to front")
                    else:
                        # Fallback: couldn't identify tabs specifically
                        self.source_page = pages[1] if "control-panel" in pages[1].url else pages[0]
                        self.destination_page = pages[0] if "destination-page" in pages[0].url else pages[1]
                        await self.broadcast_status("⚠️ Using best guess for tab assignment")
                    
                elif len(pages) == 1:
                    # Use existing tab as source, create destination
                    self.source_page = pages[0]
                    source_title = await self.source_page.title()
                    await self.broadcast_status(f"📄 Using existing tab as source: {source_title}")
                    
                    self.destination_page = await self.context.new_page()
                    await self.destination_page.goto(self.destination_url)
                    await self.broadcast_status("📄 Created new destination page")
                else:
                    # No tabs, create both
                    await self.broadcast_status("❓ No existing tabs found, creating new pages")
                    self.source_page = await self.context.new_page()
                    await self.source_page.goto(self.source_url)
                    
                    self.destination_page = await self.context.new_page()
                    await self.destination_page.goto(self.destination_url)
                    await self.broadcast_status("📄 Created new source and destination pages")
            else:
                # Original behavior: create new pages
                self.source_page = await self.context.new_page()
                await self.source_page.goto(self.source_url)
                await self.source_page.wait_for_load_state('networkidle')
                
                self.destination_page = await self.context.new_page()
                await self.destination_page.goto(self.destination_url)
                await self.destination_page.wait_for_load_state('networkidle')
            
            await self.broadcast_status("✅ Browser windows ready", step=1)
            return True
            
        except Exception as e:
            await self.broadcast_status(f"❌ Failed to setup windows: {e}")
            return False
    
    async def extract_transaction_data_from_control_panel(self, transaction_number=1):
        """Extract data from the control panel page form fields"""
        try:
            await self.broadcast_status(f"🔍 Extracting data from control panel form...", step=1)
            
            # Bring source page (control panel) to front
            await self.source_page.bring_to_front()
            
            # Extract data from the form fields in the Setup tab
            extracted_data = await self.source_page.evaluate("""
                () => {
                    const companyName = document.getElementById('companyName')?.value || '';
                    const isinCode = document.getElementById('isinCode')?.value || '';
                    const transactionType = document.getElementById('transactionType')?.value || '';
                    const transactionDate = document.getElementById('transactionDate')?.value || '';
                    const quantity = document.getElementById('quantity')?.value || '';
                    const pricePerShare = document.getElementById('pricePerShare')?.value || '';
                    const currency = document.getElementById('currency')?.value || '';
                    const exchange = document.getElementById('exchange')?.value || '';
                    const broker = document.getElementById('broker')?.value || '';
                    
                    return {
                        isin: isinCode,
                        type: transactionType,
                        company: companyName,
                        date: transactionDate,
                        quantity: quantity,
                        price: pricePerShare,
                        currency: currency,
                        exchange: exchange,
                        broker: broker
                    };
                }
            """)
            
            # If extraction failed or form is empty, use fallback data
            if not extracted_data.get('company'):
                extracted_data = {
                    'isin': 'US0378331005',
                    'type': 'BUY',
                    'company': 'Apple Inc.',
                    'date': '2024-01-15',
                    'quantity': '100',
                    'price': '195.20',
                    'currency': 'USD',
                    'exchange': 'NASDAQ',
                    'broker': 'Interactive Brokers'
                }
                await self.broadcast_status("⚠️ Using fallback data (form fields empty)")
            
            for field, value in extracted_data.items():
                await self.broadcast_status(f"  ✅ Using {field}: {value}")
                await asyncio.sleep(0.1)  # Small delay for visibility
            
            await self.broadcast_status("✅ Data extraction completed", step=1, data=extracted_data)
            return extracted_data
            
        except Exception as e:
            await self.broadcast_status(f"❌ Extraction failed: {e}")
            # Return fallback data on error
            return {
                'isin': 'US0378331005',
                'type': 'BUY',
                'company': 'Apple Inc.',
                'date': '2024-01-15',
                'quantity': '100',
                'price': '195.20',
                'currency': 'USD',
                'exchange': 'NASDAQ',
                'broker': 'Interactive Brokers'
            }
    
    async def fill_destination_form(self, data):
        """Fill the destination form with extracted data"""
        try:
            await self.broadcast_status("📝 Filling destination form...", step=2)
            
            # Bring destination page to front
            await self.destination_page.bring_to_front()
            await self.destination_page.wait_for_load_state('networkidle')
            
            # Field mapping
            field_mapping = {
                'transaction-date': data.get('date', ''),
                'company-name': data.get('company', ''),
                'isin-code': data.get('isin', ''),
                'quantity': data.get('quantity', ''),
                'price-per-share': data.get('price', ''),
                'exchange': data.get('exchange', ''),
                'broker': data.get('broker', '')
            }
            
            # Fill text fields with visible typing
            for field_id, value in field_mapping.items():
                if value:
                    try:
                        field = self.destination_page.locator(f'#{field_id}')
                        await field.clear()
                        await field.type(value, delay=100)  # Visible typing
                        await self.broadcast_status(f"  ✅ Filled {field_id}: {value}")
                        await asyncio.sleep(0.5)  # Pause between fields
                    except Exception as e:
                        await self.broadcast_status(f"  ❌ Failed to fill {field_id}: {e}")
            
            # Handle dropdowns
            dropdown_mapping = {
                'transaction-type': data.get('type', ''),
                'currency': data.get('currency', ''),
            }
            
            for field_id, value in dropdown_mapping.items():
                if value:
                    try:
                        await self.destination_page.select_option(f'#{field_id}', value)
                        await self.broadcast_status(f"  ✅ Selected {field_id}: {value}")
                        await asyncio.sleep(0.3)
                    except Exception as e:
                        await self.broadcast_status(f"  ❌ Failed to select {field_id}: {e}")
            
            # Set instrument type
            try:
                company_name = data.get('company', '').upper()
                if 'ETF' in company_name or 'VANGUARD' in company_name:
                    await self.destination_page.select_option('#instrument-type', 'etf')
                    await self.broadcast_status("  ✅ Selected instrument type: ETF")
                else:
                    await self.destination_page.select_option('#instrument-type', 'stock')
                    await self.broadcast_status("  ✅ Selected instrument type: Stock")
            except Exception as e:
                await self.broadcast_status(f"  ❌ Failed to set instrument type: {e}")
            
            await self.broadcast_status("✅ Form filling completed", step=2)
            return True
            
        except Exception as e:
            await self.broadcast_status(f"❌ Form filling failed: {e}")
            return False
    
    async def calculate_tax(self):
        """Calculate tax on the form"""
        try:
            await self.broadcast_status("🧮 Calculating tax...", step=3)
            
            # Click calculate button
            calc_button = self.destination_page.locator('button:text("Calculate Tax")')
            await calc_button.click()
            await asyncio.sleep(2)  # Wait for calculation
            
            # Extract results
            tax_result = await self.destination_page.locator('#taxCalculation').text_content()
            total_amount = await self.destination_page.locator('#total-amount').input_value()
            
            result_data = {
                'tax_result': tax_result,
                'total_amount': total_amount
            }
            
            await self.broadcast_status(f"✅ Tax calculated: {tax_result}", step=3, data=result_data)
            return result_data
            
        except Exception as e:
            await self.broadcast_status(f"❌ Tax calculation failed: {e}")
            return None
    
    async def validate_form(self):
        """Validate the destination form"""
        try:
            await self.broadcast_status("✅ Validating form...", step=4)
            
            # Click validate button
            validate_button = self.destination_page.locator('button:text("Validate Form")')
            await validate_button.click()
            await asyncio.sleep(1)
            
            # Check filled fields
            filled_fields = self.destination_page.locator('.form-input.filled')
            field_count = await filled_fields.count()
            
            is_valid = field_count > 5
            await self.broadcast_status(f"✅ Form validation: {field_count} fields filled, {'Valid' if is_valid else 'Invalid'}", step=4)
            return is_valid
            
        except Exception as e:
            await self.broadcast_status(f"❌ Form validation failed: {e}")
            return False
    
    async def take_screenshot(self, filename_prefix="automation"):
        """Take screenshots of both pages"""
        try:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            
            if self.source_page:
                await self.source_page.screenshot(path=f"screenshots/{filename_prefix}_source_{timestamp}.png")
                await self.broadcast_status(f"📸 Source screenshot saved")
            
            if self.destination_page:
                await self.destination_page.screenshot(path=f"screenshots/{filename_prefix}_destination_{timestamp}.png")
                await self.broadcast_status(f"📸 Destination screenshot saved")
                
        except Exception as e:
            await self.broadcast_status(f"❌ Screenshot failed: {e}")
    
    async def run_full_automation(self, transaction_number=1, use_existing_tabs=True):
        """Run the complete automation sequence"""
        try:
            self.is_running = True
            self.current_status = "running"
            
            await self.broadcast_status("🚀 Starting automation sequence...")
            
            # Step 1: Setup browser windows
            if not await self.setup_browser_windows(use_existing_tabs=use_existing_tabs):
                return False
            
            await self.take_screenshot("01_setup")
            
            # Step 2: Extract data from control panel
            extracted_data = await self.extract_transaction_data_from_control_panel(transaction_number)
            if not extracted_data:
                return False
            
            await self.take_screenshot("02_extracted")
            
            # Step 3: Fill form
            if not await self.fill_destination_form(extracted_data):
                return False
            
            await self.take_screenshot("03_filled")
            
            # Step 4: Calculate tax
            tax_result = await self.calculate_tax()
            if not tax_result:
                return False
            
            await self.take_screenshot("04_calculated")
            
            # Step 5: Validate
            is_valid = await self.validate_form()
            
            await self.take_screenshot("05_final")
            
            # Complete
            if is_valid:
                await self.broadcast_status("🎉 Automation completed successfully!", step=5)
                self.current_status = "completed"
            else:
                await self.broadcast_status("⚠️ Automation completed with validation warnings", step=5)
                self.current_status = "completed_warnings"
            
            return True
            
        except Exception as e:
            await self.broadcast_status(f"❌ Automation failed: {e}")
            self.current_status = "error"
            return False
        finally:
            self.is_running = False

    # Belgian Tax Automation Methods
    async def navigate_to_belgian_tax_site(self):
        """Navigate to Belgian tax declaration site"""
        try:
            await self.broadcast_status("🇧🇪 Navigating to Belgian tax site...", step=0)
            
            # Use the destination page to navigate to Belgian tax site
            belgian_tax_url = "https://divtax.minfin.fgov.be/mainPageManualDeclaration/declaration"
            await self.destination_page.goto(belgian_tax_url)
            await self.destination_page.wait_for_load_state('networkidle')
            
            await self.broadcast_status("✅ Belgian tax site loaded", step=0)
            return True
            
        except Exception as e:
            await self.broadcast_status(f"❌ Failed to load Belgian tax site: {e}")
            return False

    async def fill_belgian_tax_page1(self, form_data):
        """Fill the first page of Belgian tax declaration"""
        try:
            await self.broadcast_status("📝 Filling Belgian tax page 1...", step=1)
            
            # Wait for form to be ready
            await self.destination_page.wait_for_selector('select', timeout=10000)
            
            # 1. Tax type dropdown - should already be TOB
            tax_dropdown = await self.destination_page.query_selector('select')
            if tax_dropdown:
                current_value = await tax_dropdown.input_value()
                if "TOB" not in current_value:
                    await tax_dropdown.select_option(label="TOB - Taks op de beursverrichtingen")
                await self.broadcast_status("  ✅ Tax type: TOB selected")
            
            # 2. Declarant type radio button - default to "Ordergever"
            declarant_selector = 'input[type="radio"][value*="Ordergever"], label:has-text("Ordergever")'
            try:
                await self.destination_page.click(declarant_selector)
                await self.broadcast_status("  ✅ Declarant: Ordergever selected")
            except:
                # Try alternative selector
                await self.destination_page.click('input[type="radio"]:first-of-type')
                await self.broadcast_status("  ✅ Declarant: First option selected")
            
            # 3. Reference period - use current month/year from form data
            reference_period = form_data.get('reference_period', '06/2025')
            date_inputs = await self.destination_page.query_selector_all('input[type="text"]')
            for input_field in date_inputs:
                placeholder = await input_field.get_attribute('placeholder')
                if placeholder and ('periode' in placeholder.lower() or 'referentie' in placeholder.lower()):
                    await input_field.fill(reference_period)
                    await self.broadcast_status(f"  ✅ Reference period: {reference_period}")
                    break
            else:
                # Fallback: fill first text input
                if date_inputs:
                    await date_inputs[0].fill(reference_period)
                    await self.broadcast_status(f"  ✅ Reference period: {reference_period} (fallback)")
            
            # 4. Co-holders - default to "NN" (no)
            try:
                await self.destination_page.click('button:has-text("NN"), input[value="NN"]')
                await self.broadcast_status("  ✅ Co-holders: NN (no) selected")
            except:
                await self.broadcast_status("  ⚠️ Could not set co-holders option")
            
            # 5. Click "VOLGENDE" to proceed
            await self.destination_page.click('button:has-text("VOLGENDE")')
            await self.destination_page.wait_for_load_state('networkidle')
            await self.broadcast_status("✅ Page 1 completed - proceeding to declaration page")
            
            return True
            
        except Exception as e:
            await self.broadcast_status(f"❌ Failed to fill page 1: {e}")
            return False

    def calculate_wdrt_rate(self, transaction_data):
        """Calculate WDRT tax rate based on transaction details"""
        # Default rate mapping - you can enhance this logic
        instrument_type = transaction_data.get('instrument_type', 'stock').lower()
        transaction_type = transaction_data.get('type', 'BUY').upper()
        amount = float(transaction_data.get('price', 0)) * float(transaction_data.get('quantity', 0))
        
        # Basic rate determination (enhance based on your business rules)
        if 'etf' in instrument_type.lower():
            return "Verrichtingen bedoeld in artikel 120, 1°, WDRT - 0.12%"
        elif amount > 10000:  # Example threshold
            return "Verrichtingen bedoeld in artikel 120, 3°, WDRT - 1.32%"
        else:
            return "Verrichtingen bedoeld in artikel 120, 1°, WDRT - 0.35%"

    def consolidate_transactions(self, transactions_list):
        """Consolidate multiple transactions by WDRT rate"""
        consolidated = {}
        
        for transaction in transactions_list:
            rate_type = self.calculate_wdrt_rate(transaction)
            
            if rate_type not in consolidated:
                consolidated[rate_type] = {
                    'count': 0,
                    'total_amount': 0,
                    'rate_type': rate_type
                }
            
            amount = float(transaction.get('price', 0)) * float(transaction.get('quantity', 0))
            consolidated[rate_type]['count'] += 1
            consolidated[rate_type]['total_amount'] += amount
        
        return list(consolidated.values())

    async def fill_belgian_tax_page2(self, transaction_data):
        """Fill the second page (Aangifte) with transaction details"""
        try:
            await self.broadcast_status("📊 Filling Belgian tax declaration (Aangifte)...", step=2)
            
            # Convert single transaction to list format
            if isinstance(transaction_data, dict):
                transactions_list = [transaction_data]
            else:
                transactions_list = transaction_data
            
            # Consolidate transactions by rate
            consolidated_transactions = self.consolidate_transactions(transactions_list)
            
            await self.broadcast_status(f"📋 Processing {len(consolidated_transactions)} consolidated transaction groups")
            
            # Fill A.1 section for each rate group
            for i, transaction_group in enumerate(consolidated_transactions):
                await self.add_transaction_to_a1_section(transaction_group, i)
            
            # Click "BEREKENEN" to calculate totals
            await self.destination_page.click('button:has-text("BEREKENEN")')
            await asyncio.sleep(2)  # Wait for calculation
            
            await self.broadcast_status("✅ Tax calculation completed")
            return True
            
        except Exception as e:
            await self.broadcast_status(f"❌ Failed to fill page 2: {e}")
            return False

    async def add_transaction_to_a1_section(self, transaction_group, index=0):
        """Add a transaction group to the A.1 section"""
        try:
            section_label = "A.1. Berekening van de belasting waarvoor het plafond van art.124 WDRT niet is bereikt"
            await self.broadcast_status(f"  📝 Adding transaction group {index + 1} to section A.1")
            
            # Find A.1 section (first occurrence)
            a1_section_selectors = [
                'div:has-text("A.1."):has(select)',
                'section:has-text("A.1.") select',
                'form select:first-of-type'
            ]
            
            transaction_type_dropdown = None
            for selector in a1_section_selectors:
                try:
                    transaction_type_dropdown = await self.destination_page.query_selector(selector)
                    if transaction_type_dropdown:
                        break
                except:
                    continue
            
            if not transaction_type_dropdown:
                # Fallback: use first dropdown on page
                transaction_type_dropdown = await self.destination_page.query_selector('select')
            
            if transaction_type_dropdown:
                # Select transaction type (rate)
                rate_text = transaction_group['rate_type']
                await transaction_type_dropdown.select_option(label=rate_text)
                await self.broadcast_status(f"    ✅ Rate: {rate_text}")
            
            # Fill number of transactions
            count_input = await self.destination_page.query_selector('input[type="number"]:first-of-type, input[placeholder*="aantal"]')
            if count_input:
                await count_input.fill(str(transaction_group['count']))
                await self.broadcast_status(f"    ✅ Count: {transaction_group['count']}")
            
            # Fill taxable amount
            amount_input = await self.destination_page.query_selector('input[placeholder*="€"]:first-of-type, input[type="number"]:nth-of-type(2)')
            if amount_input:
                formatted_amount = f"{transaction_group['total_amount']:.2f}"
                await amount_input.fill(formatted_amount)
                await self.broadcast_status(f"    ✅ Amount: €{formatted_amount}")
            
            # Click "Toevoegen" to add this line item
            add_button = await self.destination_page.query_selector('button:has-text("Toevoegen")')
            if add_button:
                await add_button.click()
                await asyncio.sleep(1)  # Wait for line item to be added
                await self.broadcast_status(f"    ✅ Transaction group added to declaration")
            
        except Exception as e:
            await self.broadcast_status(f"    ❌ Failed to add transaction group: {e}")

    async def run_belgian_tax_automation(self, transaction_number=1):
        """Complete Belgian tax automation flow"""
        try:
            # Step 1: Extract transaction data from control panel
            extracted_data = await self.extract_transaction_data_from_control_panel(transaction_number)
            
            if not extracted_data:
                await self.broadcast_status("❌ No transaction data to process")
                return False
            
            # Step 2: Navigate to Belgian tax site
            if not await self.navigate_to_belgian_tax_site():
                return False
            
            # Step 3: Fill page 1 (declaration setup)
            form_config = {
                'reference_period': extracted_data.get('date', '06/2025')[:7].replace('-', '/')  # Convert to MM/YYYY format
            }
            
            if not await self.fill_belgian_tax_page1(form_config):
                return False
            
            # Step 4: Fill page 2 (transaction details)
            if not await self.fill_belgian_tax_page2(extracted_data):
                return False
            
            await self.broadcast_status("🎉 Belgian tax automation completed successfully!")
            
            # Take final screenshot
            await self.take_screenshot("belgian_tax_completed.png")
            
            return True
            
        except Exception as e:
            await self.broadcast_status(f"❌ Belgian tax automation failed: {e}")
            return False

    async def handle_client_message(self, websocket, message):
        """Handle incoming WebSocket messages"""
        try:
            data = json.loads(message)
            command = data.get('command')
            params = data.get('params', {})
            
            logger.info(f"Received command: {command}")
            
            if command == 'start_automation':
                transaction_number = params.get('transaction', 1)
                connect_existing = params.get('connect_existing', True)
                use_existing_tabs = params.get('use_existing_tabs', True)
                if not self.is_running:
                    if not self.browser:
                        await self.start_browser(connect_to_existing=connect_existing)
                    await self.run_full_automation(transaction_number, use_existing_tabs=use_existing_tabs)
                else:
                    await self.broadcast_status("❌ Automation already running")
            
            elif command == 'start_belgian_tax':
                transaction_number = params.get('transaction', 1)
                connect_existing = params.get('connect_existing', True)
                if not self.is_running:
                    if not self.browser:
                        await self.start_browser(connect_to_existing=connect_existing)
                    await self.run_belgian_tax_automation(transaction_number)
                else:
                    await self.broadcast_status("❌ Automation already running")
            
            elif command == 'stop_automation':
                self.is_running = False
                self.current_status = "stopped"
                await self.broadcast_status("🛑 Automation stopped")
            
            elif command == 'take_screenshot':
                await self.take_screenshot()
            
            elif command == 'connect_browser':
                # Command to connect to existing browser without starting automation
                logger.info("Processing connect_browser command")
                if not self.browser:
                    success = await self.start_browser(connect_to_existing=True)
                    if success:
                        await self.broadcast_status("✅ Connected to existing browser")
                    else:
                        await self.broadcast_status("❌ Failed to connect to browser")
                else:
                    await self.broadcast_status("ℹ️ Already connected to browser")
            
            elif command == 'select_destination_tab':
                logger.info("Processing select_destination_tab command")
                # User can bring a tab to front and then call this to set it as destination
                if self.context:
                    pages = self.context.pages
                    # Find the most recently active page (usually the one brought to front)
                    if pages:
                        # Get the page that was last brought to front or is currently active
                        active_page = None
                        for page in pages:
                            try:
                                # Check if this page is currently visible/active
                                is_visible = await page.evaluate('document.visibilityState === "visible"')
                                if is_visible:
                                    active_page = page
                                    break
                            except:
                                continue
                        
                        if active_page:
                            self.destination_page = active_page
                            title = await active_page.title()
                            url = active_page.url
                            await self.broadcast_status(f"🎯 Destination tab set to: {title}")
                            await websocket.send(json.dumps({
                                "type": "destination_selected",
                                "title": title,
                                "url": url
                            }))
                        else:
                            await self.broadcast_status("❌ No active tab found")
                else:
                    await self.broadcast_status("❌ No browser context available - use 'Connect Browser' first")
            
            elif command == 'list_tabs':
                logger.info("Processing list_tabs command")
                # List all open tabs so user can see what's available
                if self.context:
                    pages = self.context.pages
                    tabs_info = []
                    logger.info(f"Found {len(pages)} pages in context")
                    for i, page in enumerate(pages):
                        try:
                            title = await page.title()
                            url = page.url
                            tabs_info.append({"index": i, "title": title, "url": url})
                            logger.info(f"Tab {i}: {title} - {url}")
                        except Exception as e:
                            logger.info(f"Error getting info for tab {i}: {e}")
                            tabs_info.append({"index": i, "title": "Unknown", "url": "Unknown"})
                    
                    await websocket.send(json.dumps({
                        "type": "tabs_list",
                        "tabs": tabs_info
                    }))
                else:
                    await self.broadcast_status("❌ No browser context available - use 'Connect Browser' first")
            
            elif command == 'get_status':
                await websocket.send(json.dumps({
                    "type": "status_response",
                    "status": self.current_status,
                    "is_running": self.is_running
                }))
            
            else:
                logger.warning(f"Unknown command received: {command}")
                await self.broadcast_status(f"❌ Unknown command: {command}")
            
        except json.JSONDecodeError:
            await websocket.send(json.dumps({
                "type": "error",
                "message": "Invalid JSON message"
            }))
        except Exception as e:
            await websocket.send(json.dumps({
                "type": "error", 
                "message": str(e)
            }))
    
    async def handle_client(self, websocket):
        """Handle WebSocket client connection"""
        self.connected_clients.add(websocket)
        logger.info(f"Client connected: {websocket.remote_address}")
        
        try:
            # Send initial status
            await websocket.send(json.dumps({
                "type": "connection_established",
                "status": self.current_status,
                "is_running": self.is_running
            }))
            
            async for message in websocket:
                await self.handle_client_message(websocket, message)
                
        except websockets.exceptions.ConnectionClosed:
            logger.info(f"Client disconnected: {websocket.remote_address}")
        except Exception as e:
            logger.error(f"Error handling client: {e}")
        finally:
            self.connected_clients.discard(websocket)
    
    async def start_server(self, host="localhost", port=8765):
        """Start the WebSocket server"""
        logger.info(f"Starting automation server on {host}:{port}")
        
        async with websockets.serve(self.handle_client, host, port):
            logger.info("Automation server started. Waiting for connections...")
            await asyncio.Future()  # Run forever


async def main():
    """Main function to start the server"""
    server = PlaywrightAutomationServer()
    
    try:
        await server.start_server()
    except KeyboardInterrupt:
        logger.info("Server interrupted by user")
    except Exception as e:
        logger.error(f"Server error: {e}")
    finally:
        await server.stop_browser()


if __name__ == "__main__":
    asyncio.run(main())