"""
Multi-Window Playwright Demo - Realistic Browser Automation
=========================================================

This script demonstrates how to:
1. Work with multiple browser tabs/windows simultaneously
2. Extract data from one page while controlling another
3. Simulate real-world browser automation scenarios
4. Communicate between control panel and target pages

Run with: python playwright_multi_window_demo.py
"""

from playwright.sync_api import sync_playwright, Page, BrowserContext
import time
import json
import argparse


class MultiWindowPlaywrightDemo:
    def __init__(self):
        self.extracted_data = {}
        self.source_url = "http://localhost:8080/test-pages/source-page.html"
        self.destination_url = "http://localhost:8080/test-pages/destination-page.html"
        self.control_panel_url = "http://localhost:8080/test-pages/control-panel.html"
        
        self.source_page = None
        self.destination_page = None
        self.control_page = None
        self.context = None
    
    def setup_browser_windows(self, browser_context: BrowserContext, show_control_panel=True):
        """Set up multiple browser windows for realistic demo"""
        print("🪟 Setting up browser windows...")
        
        # Create source page
        self.source_page = browser_context.new_page()
        self.source_page.goto(self.source_url)
        self.source_page.set_viewport_size({"width": 800, "height": 600})
        print("  ✅ Source page loaded")
        
        # Create destination page  
        self.destination_page = browser_context.new_page()
        self.destination_page.goto(self.destination_url)
        self.destination_page.set_viewport_size({"width": 800, "height": 600})
        print("  ✅ Destination page loaded")
        
        # Create control panel (optional)
        if show_control_panel:
            self.control_page = browser_context.new_page()
            self.control_page.goto(self.control_panel_url)
            self.control_page.set_viewport_size({"width": 400, "height": 700})
            print("  ✅ Control panel loaded")
        
        # Arrange windows (simulate side-by-side layout)
        print("  🎯 Windows arranged for side-by-side viewing")
        return True
    
    def extract_from_source_page(self, transaction_number=1):
        """Extract transaction data from source page"""
        print(f"\n🔍 Extracting transaction #{transaction_number} from source page...")
        
        if not self.source_page:
            raise Exception("Source page not initialized")
        
        # Bring source page to focus
        self.source_page.bring_to_front()
        
        # Define selectors for the transaction
        selectors = {
            'isin': f'#isin-{transaction_number}',
            'type': f'#type-{transaction_number}',
            'company': f'#company-{transaction_number}',
            'date': f'#date-{transaction_number}',
            'quantity': f'#quantity-{transaction_number}',
            'price': f'#price-{transaction_number}',
            'currency': f'#currency-{transaction_number}',
            'exchange': f'#exchange-{transaction_number}',
            'broker': f'#broker-{transaction_number}',
            'total': f'#total-{transaction_number}',
            'tax': f'#tax-{transaction_number}'
        }
        
        # Extract data
        extracted = {}
        for field, selector in selectors.items():
            try:
                element = self.source_page.locator(selector)
                value = element.text_content().strip()
                extracted[field] = value
                print(f"  ✅ {field}: {value}")
            except Exception as e:
                print(f"  ❌ Failed to extract {field}: {e}")
                extracted[field] = ""
        
        # Highlight the transaction being extracted (visual feedback)
        try:
            highlight_btn = self.source_page.locator(f'button[onclick="highlightTransaction({transaction_number})"]')
            highlight_btn.click()
            print(f"  🎯 Highlighted transaction #{transaction_number}")
            time.sleep(1)  # Allow user to see the highlight
        except Exception as e:
            print(f"  ⚠️ Could not highlight transaction: {e}")
        
        self.extracted_data = extracted
        return extracted
    
    def fill_destination_form(self, data):
        """Fill the destination form with extracted data"""
        print(f"\n📝 Filling destination form...")
        
        if not self.destination_page:
            raise Exception("Destination page not initialized")
        
        # Bring destination page to focus
        self.destination_page.bring_to_front()
        
        # Wait for page to be ready
        self.destination_page.wait_for_load_state('networkidle')
        
        # Field mapping from extracted data to form fields
        field_mapping = {
            'transaction-date': data.get('date', ''),
            'company-name': data.get('company', ''),
            'isin-code': data.get('isin', ''),
            'quantity': data.get('quantity', ''),
            'price-per-share': data.get('price', ''),
            'exchange': data.get('exchange', ''),
            'broker': data.get('broker', '')
        }
        
        # Fill form fields with typing animation
        for field_id, value in field_mapping.items():
            if value:
                try:
                    # Clear field first
                    field = self.destination_page.locator(f'#{field_id}')
                    field.clear()
                    
                    # Type value with realistic speed
                    field.type(value, delay=50)  # 50ms delay between characters
                    print(f"  ✅ Typed {field_id}: {value}")
                    
                    time.sleep(0.3)  # Pause between fields
                except Exception as e:
                    print(f"  ❌ Failed to fill {field_id}: {e}")
        
        # Handle dropdowns
        dropdown_mapping = {
            'transaction-type': data.get('type', ''),
            'currency': data.get('currency', ''),
        }
        
        for field_id, value in dropdown_mapping.items():
            if value:
                try:
                    self.destination_page.select_option(f'#{field_id}', value)
                    print(f"  ✅ Selected {field_id}: {value}")
                    time.sleep(0.2)
                except Exception as e:
                    print(f"  ❌ Failed to select {field_id}: {e}")
        
        # Set instrument type based on company name
        try:
            company_name = data.get('company', '').upper()
            if 'ETF' in company_name or 'VANGUARD' in company_name:
                self.destination_page.select_option('#instrument-type', 'etf')
                print("  ✅ Selected instrument type: ETF")
            else:
                self.destination_page.select_option('#instrument-type', 'stock')
                print("  ✅ Selected instrument type: Stock")
        except Exception as e:
            print(f"  ❌ Failed to set instrument type: {e}")
    
    def calculate_tax_on_destination(self):
        """Calculate tax on the destination form"""
        print(f"\n🧮 Calculating tax on destination form...")
        
        if not self.destination_page:
            raise Exception("Destination page not initialized")
        
        try:
            # Click calculate button
            calc_button = self.destination_page.locator('button:text("Calculate Tax")')
            calc_button.click()
            print("  ✅ Clicked calculate tax button")
            
            # Wait for calculation
            time.sleep(1)
            
            # Extract results
            tax_result = self.destination_page.locator('#taxCalculation').text_content()
            total_amount = self.destination_page.locator('#total-amount').input_value()
            
            print(f"  💰 Tax calculation: {tax_result}")
            print(f"  💵 Total amount: €{total_amount}")
            
            return {
                'tax_result': tax_result,
                'total_amount': total_amount
            }
        except Exception as e:
            print(f"  ❌ Failed to calculate tax: {e}")
            return None
    
    def validate_destination_form(self):
        """Validate the destination form"""
        print(f"\n✅ Validating destination form...")
        
        try:
            # Click validate button
            validate_button = self.destination_page.locator('button:text("Validate Form")')
            validate_button.click()
            print("  ✅ Clicked validate button")
            
            time.sleep(1)
            
            # Check filled fields
            filled_fields = self.destination_page.locator('.form-input.filled')
            field_count = filled_fields.count()
            print(f"  📊 Filled fields: {field_count}")
            
            return field_count > 5
        except Exception as e:
            print(f"  ❌ Failed to validate form: {e}")
            return False
    
    def update_control_panel(self, status_message, step_number=None):
        """Update the control panel with current status"""
        if not self.control_page:
            return
        
        try:
            # Update status via JavaScript injection
            self.control_page.evaluate(f"""
                if (typeof log === 'function') {{
                    log('{status_message}');
                }}
                if (typeof updateStatus === 'function') {{
                    updateStatus('{status_message}', 'running');
                }}
            """)
            
            # Update step progress
            if step_number:
                self.control_page.evaluate(f"""
                    const step = document.getElementById('step{step_number}');
                    if (step) {{
                        step.checked = true;
                        step.style.opacity = '1';
                    }}
                """)
        except Exception as e:
            print(f"  ⚠️ Could not update control panel: {e}")
    
    def take_multi_window_screenshot(self, filename_prefix):
        """Take screenshots of all windows"""
        print(f"  📸 Taking screenshots...")
        
        try:
            if self.source_page:
                self.source_page.screenshot(path=f"screenshots/{filename_prefix}_source.png")
                print(f"    ✅ Source screenshot saved")
            
            if self.destination_page:
                self.destination_page.screenshot(path=f"screenshots/{filename_prefix}_destination.png")
                print(f"    ✅ Destination screenshot saved")
            
            if self.control_page:
                self.control_page.screenshot(path=f"screenshots/{filename_prefix}_control.png")
                print(f"    ✅ Control panel screenshot saved")
                
        except Exception as e:
            print(f"    ❌ Failed to take screenshots: {e}")
    
    def demonstrate_cross_window_automation(self, transaction_number=1, show_control_panel=True, slow_motion=False):
        """Demonstrate automation across multiple browser windows"""
        print("🚀 Starting Multi-Window Playwright Automation Demo")
        print("=" * 60)
        
        with sync_playwright() as playwright:
            # Launch browser with multiple windows capability
            browser = playwright.chromium.launch(
                headless=False,  # Always show browser for multi-window demo
                slow_mo=500 if slow_motion else 100
            )
            
            self.context = browser.new_context()
            
            try:
                # Step 1: Set up browser windows
                self.setup_browser_windows(self.context, show_control_panel)
                self.take_multi_window_screenshot("01_initial_setup")
                
                # Step 2: Extract data from source
                self.update_control_panel("🔍 Extracting data from source page...", 1)
                extracted_data = self.extract_from_source_page(transaction_number)
                self.take_multi_window_screenshot("02_data_extracted")
                time.sleep(1 if slow_motion else 0.5)
                
                # Step 3: Fill destination form
                self.update_control_panel("📝 Filling destination form...", 2)
                self.fill_destination_form(extracted_data)
                self.take_multi_window_screenshot("03_form_filled")
                time.sleep(1 if slow_motion else 0.5)
                
                # Step 4: Calculate tax
                self.update_control_panel("🧮 Calculating tax...", 3)
                tax_calculation = self.calculate_tax_on_destination()
                self.take_multi_window_screenshot("04_tax_calculated")
                time.sleep(1 if slow_motion else 0.5)
                
                # Step 5: Validate form
                self.update_control_panel("✅ Validating form...", 4)
                is_valid = self.validate_destination_form()
                self.take_multi_window_screenshot("05_form_validated")
                
                # Final status
                if is_valid:
                    self.update_control_panel("🎉 Automation completed successfully!", 5)
                    print(f"\n🎉 Multi-Window Demo Completed Successfully!")
                else:
                    self.update_control_panel("❌ Form validation failed", 5)
                    print(f"\n❌ Demo completed with validation errors")
                
                # Summary
                print("=" * 60)
                print(f"📊 Transaction processed: {extracted_data.get('company', 'Unknown')}")
                print(f"🏷️  ISIN: {extracted_data.get('isin', 'Unknown')}")
                print(f"💰 Amount: €{extracted_data.get('total', '0')}")
                if tax_calculation:
                    print(f"🧮 Tax: {tax_calculation.get('tax_result', 'Unknown')}")
                print(f"✅ Valid: {'Yes' if is_valid else 'No'}")
                print(f"📸 Screenshots saved in screenshots/ folder")
                
                # Keep browser open for demonstration
                print(f"\n⏳ Browser windows will remain open for 10 seconds...")
                time.sleep(10)
                
            except Exception as e:
                print(f"❌ Demo failed: {e}")
                self.take_multi_window_screenshot("error_state")
            finally:
                browser.close()


def main():
    """Main function with demo options"""
    import os
    
    # Create screenshots directory
    os.makedirs("screenshots", exist_ok=True)
    
    # Parse command line arguments
    parser = argparse.ArgumentParser(description='Multi-Window Playwright Demo')
    parser.add_argument('--transaction', type=int, default=1, choices=[1, 2, 3],
                       help='Transaction number to extract (1, 2, or 3)')
    parser.add_argument('--no-control', action='store_true',
                       help='Don\'t show control panel window')
    parser.add_argument('--slow', action='store_true',
                       help='Use slow motion for better visibility')
    
    args = parser.parse_args()
    
    demo = MultiWindowPlaywrightDemo()
    demo.demonstrate_cross_window_automation(
        transaction_number=args.transaction,
        show_control_panel=not args.no_control,
        slow_motion=args.slow
    )


if __name__ == "__main__":
    main()