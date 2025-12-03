"""
Belgian Tax Declaration Automation
Handles the TOB (Taks op de beursverrichtingen) form automation
for https://divtax.minfin.fgov.be/mainPageManualDeclaration/declaration
"""

import asyncio
import logging
from playwright.async_api import async_playwright, Page, Browser, BrowserContext

class BelgianTaxAutomation:
    def __init__(self):
        self.browser = None
        self.context = None
        self.page = None
        self.logger = logging.getLogger(__name__)
        
        # Configuration for the Belgian tax form
        self.base_url = "https://divtax.minfin.fgov.be/mainPageManualDeclaration/declaration"
        
        # Default form values
        self.default_config = {
            "tax_type": "TOB - Taks op de beursverrichtingen",
            "declarant_type": "Ordergever",  # Ordergever | Tussenpersoon | Aansprakelijke vertegenwoordiger
            "reference_period": "06/2025",
            "has_co_holders": False  # True for KBO, False for NN
        }
    
    async def setup_browser(self, use_existing=True, headless=False):
        """Setup browser connection"""
        try:
            playwright = await async_playwright().start()
            
            if use_existing:
                try:
                    # Try to connect to existing browser with debugging port
                    self.browser = await playwright.chromium.connect_over_cdp("http://localhost:9222")
                    self.context = self.browser.contexts[0] if self.browser.contexts else await self.browser.new_context()
                    self.page = await self.context.new_page()
                    self.logger.info("Connected to existing browser")
                except Exception as e:
                    self.logger.warning(f"Could not connect to existing browser: {e}")
                    raise
            else:
                # Launch new browser
                self.browser = await playwright.chromium.launch(headless=headless)
                self.context = await self.browser.new_context()
                self.page = await self.context.new_page()
                self.logger.info("Launched new browser")
                
        except Exception as e:
            self.logger.error(f"Browser setup failed: {e}")
            raise
    
    async def navigate_to_declaration_page(self):
        """Navigate to the declaration form page"""
        try:
            await self.page.goto(self.base_url)
            await self.page.wait_for_load_state('networkidle')
            self.logger.info("Navigated to Belgian tax declaration page")
            
            # Wait for the form to be visible
            await self.page.wait_for_selector('select', timeout=10000)
            
        except Exception as e:
            self.logger.error(f"Navigation failed: {e}")
            raise
    
    async def fill_page_1_form(self, config=None):
        """Fill the first page of the Belgian tax declaration form"""
        try:
            form_config = {**self.default_config, **(config or {})}
            
            self.logger.info("Starting to fill Page 1 form fields...")
            
            # 1. Select tax type (dropdown)
            tax_type_selector = 'select'  # We'll need to be more specific
            await self.page.wait_for_selector(tax_type_selector)
            
            # Check if TOB is already selected or select it
            current_value = await self.page.input_value(tax_type_selector)
            if "TOB" not in current_value:
                await self.page.select_option(tax_type_selector, label=form_config["tax_type"])
                self.logger.info(f"Selected tax type: {form_config['tax_type']}")
            else:
                self.logger.info("TOB tax type already selected")
            
            # 2. Select declarant type (radio buttons)
            declarant_mapping = {
                "Ordergever": "Ordergever",
                "Tussenpersoon": "Tussenpersoon", 
                "Aansprakelijke vertegenwoordiger": "Aansprakelijke vertegenwoordiger"
            }
            
            declarant_type = form_config["declarant_type"]
            if declarant_type in declarant_mapping:
                # Click the radio button for the declarant type
                declarant_selector = f'input[type="radio"][value*="{declarant_type}"], label:has-text("{declarant_type}")'
                await self.page.click(declarant_selector)
                self.logger.info(f"Selected declarant type: {declarant_type}")
            
            # 3. Fill reference period (date field)
            reference_period = form_config["reference_period"]
            date_selector = 'input[type="text"]'  # Will need to be more specific
            
            # Try to find date input field and fill it
            await self.page.fill(date_selector, reference_period)
            self.logger.info(f"Set reference period: {reference_period}")
            
            # 4. Set co-holders option (KBO/NN toggle)
            has_co_holders = form_config["has_co_holders"]
            
            if has_co_holders:
                # Click KBO button
                await self.page.click('button:has-text("KBO"), input[value="KBO"]')
                self.logger.info("Selected KBO (has co-holders)")
            else:
                # Click NN button  
                await self.page.click('button:has-text("NN"), input[value="NN"]')
                self.logger.info("Selected NN (no co-holders)")
            
            # 5. Click "VOLGENDE" (Next) button to proceed
            next_button = 'button:has-text("VOLGENDE")'
            await self.page.click(next_button)
            self.logger.info("Clicked VOLGENDE to proceed to next page")
            
            # Wait for next page to load
            await self.page.wait_for_load_state('networkidle')
            
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to fill Page 1 form: {e}")
            return False
    
    async def take_screenshot(self, filename="belgian_tax_page1.png"):
        """Take screenshot of current page"""
        try:
            await self.page.screenshot(path=filename)
            self.logger.info(f"Screenshot saved: {filename}")
        except Exception as e:
            self.logger.error(f"Screenshot failed: {e}")
    
    async def close_browser(self):
        """Clean up browser resources"""
        try:
            if self.browser:
                await self.browser.close()
                self.logger.info("Browser closed")
        except Exception as e:
            self.logger.error(f"Error closing browser: {e}")

# Usage example
async def run_belgian_tax_automation():
    """Example of how to run the automation"""
    automation = BelgianTaxAutomation()
    
    try:
        # Setup browser (try to use existing one first)
        await automation.setup_browser(use_existing=True)
        
        # Navigate to the form
        await automation.navigate_to_declaration_page()
        
        # Take screenshot before filling
        await automation.take_screenshot("before_filling.png")
        
        # Fill the first page
        config = {
            "declarant_type": "Ordergever",
            "reference_period": "06/2025", 
            "has_co_holders": False
        }
        
        success = await automation.fill_page_1_form(config)
        
        if success:
            # Take screenshot after filling
            await automation.take_screenshot("after_filling_page1.png")
            print("✅ Page 1 completed successfully!")
        else:
            print("❌ Failed to fill Page 1")
            
    except Exception as e:
        print(f"❌ Automation failed: {e}")
        
    finally:
        await automation.close_browser()

if __name__ == "__main__":
    asyncio.run(run_belgian_tax_automation())