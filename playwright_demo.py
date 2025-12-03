"""
Playwright Demo Script - Data Extraction and Transfer
=====================================================

This script demonstrates how to:
1. Extract transaction data from a source page
2. Navigate to a destination page (tax form)
3. Fill the form with the extracted data
4. Perform calculations and validations

Run with: python playwright_demo.py
"""

from playwright.sync_api import sync_playwright
import time
import json


class PlaywrightTaxFormDemo:
    def __init__(self):
        self.extracted_data = {}
        self.source_url = "http://localhost:8080/test-pages/source-page.html"
        self.destination_url = "http://localhost:8080/test-pages/destination-page.html"
    
    def extract_transaction_data(self, page, transaction_number=1):
        """Extract data from the source page for a specific transaction"""
        print(f"\n🔍 Extracting data from Transaction #{transaction_number}...")
        
        # Navigate to source page
        page.goto(self.source_url)
        page.wait_for_load_state('networkidle')
        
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
        
        # Extract data using Playwright
        extracted = {}
        for field, selector in selectors.items():
            try:
                element = page.locator(selector)
                value = element.text_content().strip()
                extracted[field] = value
                print(f"  ✅ {field}: {value}")
            except Exception as e:
                print(f"  ❌ Failed to extract {field}: {e}")
                extracted[field] = ""
        
        # Highlight the extracted transaction (visual feedback)
        page.click(f'button[onclick="highlightTransaction({transaction_number})"]')
        time.sleep(1)
        
        self.extracted_data = extracted
        return extracted
    
    def fill_tax_form(self, page, data):
        """Fill the Belgian tax form with extracted data"""
        print(f"\n📝 Filling tax form with extracted data...")
        
        # Navigate to destination page
        page.goto(self.destination_url)
        page.wait_for_load_state('networkidle')
        
        # Field mapping from extracted data to form fields
        field_mapping = {
            'transaction-date': data['date'],
            'company-name': data['company'],
            'isin-code': data['isin'],
            'quantity': data['quantity'],
            'price-per-share': data['price'],
            'exchange': data['exchange'],
            'broker': data['broker']
        }
        
        # Fill form fields
        for field_id, value in field_mapping.items():
            if value:
                try:
                    # Type into input fields
                    if field_id == 'transaction-date':
                        # Convert date format if needed
                        page.fill(f'#{field_id}', value)
                    else:
                        page.fill(f'#{field_id}', value)
                    
                    print(f"  ✅ Filled {field_id}: {value}")
                    time.sleep(0.2)  # Small delay for visual effect
                except Exception as e:
                    print(f"  ❌ Failed to fill {field_id}: {e}")
        
        # Handle dropdowns
        try:
            # Set transaction type
            page.select_option('#transaction-type', data['type'])
            print(f"  ✅ Selected transaction type: {data['type']}")
            
            # Set currency
            page.select_option('#currency', data['currency'])
            print(f"  ✅ Selected currency: {data['currency']}")
            
            # Set instrument type based on ISIN (simple logic)
            if 'ETF' in data['company'].upper() or 'VANGUARD' in data['company'].upper():
                page.select_option('#instrument-type', 'etf')
                print("  ✅ Selected instrument type: ETF")
            else:
                page.select_option('#instrument-type', 'stock')
                print("  ✅ Selected instrument type: Stock")
                
        except Exception as e:
            print(f"  ❌ Failed to set dropdown: {e}")
    
    def calculate_tax(self, page):
        """Trigger tax calculation and extract the result"""
        print(f"\n🧮 Calculating Belgian tax...")
        
        try:
            # Click calculate button
            page.click('button:text("Calculate Tax")')
            time.sleep(1)
            
            # Extract the calculated tax
            tax_result = page.locator('#taxCalculation').text_content()
            print(f"  ✅ Tax calculation result: {tax_result}")
            
            # Extract total amount
            total_amount = page.locator('#total-amount').input_value()
            print(f"  ✅ Total amount: €{total_amount}")
            
            return {
                'tax_result': tax_result,
                'total_amount': total_amount
            }
        except Exception as e:
            print(f"  ❌ Failed to calculate tax: {e}")
            return None
    
    def validate_form(self, page):
        """Validate the form and check for errors"""
        print(f"\n✅ Validating form...")
        
        try:
            # Click validate button
            page.click('button:text("Validate Form")')
            time.sleep(1)
            
            # Check for validation status in status bar
            status_bar = page.locator('#statusBar')
            if status_bar.is_visible():
                status_text = status_bar.text_content()
                print(f"  📋 Validation status: {status_text}")
            
            # Count filled fields
            filled_fields = page.locator('.form-input.filled')
            field_count = filled_fields.count()
            print(f"  📊 Filled fields: {field_count}")
            
            return field_count > 5  # Consider valid if more than 5 fields filled
        except Exception as e:
            print(f"  ❌ Failed to validate form: {e}")
            return False
    
    def take_screenshot(self, page, filename):
        """Take a screenshot for documentation"""
        try:
            page.screenshot(path=f"screenshots/{filename}")
            print(f"  📸 Screenshot saved: screenshots/{filename}")
        except Exception as e:
            print(f"  ❌ Failed to take screenshot: {e}")
    
    def run_demo(self, transaction_number=1, headless=False):
        """Run the complete demo"""
        print("🚀 Starting Playwright Tax Form Automation Demo")
        print("=" * 50)
        
        with sync_playwright() as playwright:
            # Launch browser
            browser = playwright.chromium.launch(headless=headless)
            context = browser.new_context(viewport={'width': 1280, 'height': 720})
            page = context.new_page()
            
            try:
                # Step 1: Extract data from source page
                extracted_data = self.extract_transaction_data(page, transaction_number)
                
                # Step 2: Fill tax form
                self.fill_tax_form(page, extracted_data)
                
                # Take screenshot of filled form
                self.take_screenshot(page, f"filled_form_transaction_{transaction_number}.png")
                
                # Step 3: Calculate tax
                tax_calculation = self.calculate_tax(page)
                
                # Step 4: Validate form
                is_valid = self.validate_form(page)
                
                # Take final screenshot
                self.take_screenshot(page, f"final_result_transaction_{transaction_number}.png")
                
                # Summary
                print(f"\n🎉 Demo Completed Successfully!")
                print("=" * 50)
                print(f"Transaction processed: {extracted_data.get('company', 'Unknown')}")
                print(f"ISIN: {extracted_data.get('isin', 'Unknown')}")
                print(f"Amount: €{extracted_data.get('total', '0')}")
                if tax_calculation:
                    print(f"Tax calculated: {tax_calculation.get('tax_result', 'Unknown')}")
                print(f"Form valid: {'✅ Yes' if is_valid else '❌ No'}")
                
                # Keep browser open for 5 seconds to see result
                if not headless:
                    print(f"\n⏳ Browser will remain open for 5 seconds...")
                    time.sleep(5)
                
            except Exception as e:
                print(f"❌ Demo failed: {e}")
                self.take_screenshot(page, "error_screenshot.png")
            finally:
                browser.close()


def main():
    """Main function with demo options"""
    import os
    import argparse
    
    # Create screenshots directory
    os.makedirs("screenshots", exist_ok=True)
    
    # Parse command line arguments
    parser = argparse.ArgumentParser(description='Playwright Tax Form Demo')
    parser.add_argument('--transaction', type=int, default=1, choices=[1, 2, 3],
                       help='Transaction number to extract (1, 2, or 3)')
    parser.add_argument('--headless', action='store_true',
                       help='Run in headless mode')
    parser.add_argument('--all', action='store_true',
                       help='Run demo for all transactions')
    
    args = parser.parse_args()
    
    demo = PlaywrightTaxFormDemo()
    
    if args.all:
        # Run for all transactions
        for i in range(1, 4):
            print(f"\n{'='*20} Transaction {i} {'='*20}")
            demo.run_demo(transaction_number=i, headless=args.headless)
            if i < 3:
                time.sleep(2)  # Brief pause between transactions
    else:
        # Run for single transaction
        demo.run_demo(transaction_number=args.transaction, headless=args.headless)


if __name__ == "__main__":
    main()