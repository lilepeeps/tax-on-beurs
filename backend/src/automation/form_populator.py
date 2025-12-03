"""
Form Populator - Specialized Belgian Tax Form Population Module

This module provides specialized form population logic for Belgian tax forms,
integrating FormMapping definitions with transaction data validation and 
Belgian tax compliance requirements.
"""

import re
import json
from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime, date
from decimal import Decimal, ROUND_HALF_UP
from dataclasses import dataclass

# Local imports
from models.form_mapping import FormMapping, FieldMapping, ValidationPattern
from models.automation_session import AutomationAction, ActionType


class FormPopulationError(Exception):
    """Base exception for form population errors"""
    pass


class ValidationError(FormPopulationError):
    """Raised when data validation fails"""
    pass


class MappingError(FormPopulationError):
    """Raised when field mapping is invalid"""
    pass


@dataclass
class PopulatedField:
    """Represents a populated form field with validation results"""
    field_name: str
    original_value: Any
    formatted_value: str
    mapping_used: FieldMapping
    validation_passed: bool = True
    validation_errors: List[str] = None
    transformation_applied: Optional[str] = None
    
    def __post_init__(self):
        if self.validation_errors is None:
            self.validation_errors = []


class BelgianTaxValidator:
    """Specialized validation for Belgian tax requirements"""
    
    # Belgian date formats
    BELGIAN_DATE_FORMATS = [
        "%d/%m/%Y",  # 01/12/2024
        "%d-%m-%Y",  # 01-12-2024
        "%d.%m.%Y",  # 01.12.2024
        "%Y-%m-%d",  # 2024-12-01 (ISO)
    ]
    
    # Belgian currency format
    BELGIAN_DECIMAL_SEPARATOR = ","
    BELGIAN_THOUSANDS_SEPARATOR = "."
    
    # ISIN validation pattern
    ISIN_PATTERN = re.compile(r'^[A-Z]{2}[A-Z0-9]{9}[0-9]$')
    
    # Belgian broker list (common ones)
    BELGIAN_BROKERS = [
        "KBC Securities", "ING Bank", "Belfius Bank", "BNP Paribas Fortis",
        "Interactive Brokers", "DEGIRO", "Bolero", "Keytrade Bank",
        "Lynx Broker", "BinckBank"
    ]
    
    # Currency codes (ISO 4217)
    SUPPORTED_CURRENCIES = [
        "EUR", "USD", "GBP", "JPY", "CHF", "CAD", "AUD", "SEK", "NOK", "DKK"
    ]
    
    # Transaction types for Belgian tax
    TRANSACTION_TYPES = ["BUY", "SELL", "DIVIDEND", "SPLIT", "MERGER", "SPINOFF"]
    
    def __init__(self):
        # Exchange rate data (simplified - in production, fetch from API)
        self.exchange_rates = {
            "USD": 0.85,  # USD to EUR
            "GBP": 1.17,  # GBP to EUR
            "JPY": 0.0057,  # JPY to EUR
            "CHF": 0.93,  # CHF to EUR
            "CAD": 0.62,  # CAD to EUR
            "AUD": 0.56,  # AUD to EUR
            "EUR": 1.0    # EUR to EUR
        }
    
    def validate_date(self, date_value: Any) -> Tuple[bool, str, Optional[str]]:
        """Validate and format date for Belgian tax forms"""
        if not date_value:
            return False, "", "Date is required"
        
        # Convert to string if needed
        date_str = str(date_value).strip()
        
        # Try parsing with different formats
        for fmt in self.BELGIAN_DATE_FORMATS:
            try:
                parsed_date = datetime.strptime(date_str, fmt)
                
                # Validate date range (reasonable for stock transactions)
                current_year = datetime.now().year
                if parsed_date.year < 1990 or parsed_date.year > current_year:
                    return False, date_str, f"Date year must be between 1990 and {current_year}"
                
                # Format as DD/MM/YYYY for Belgian forms
                formatted_date = parsed_date.strftime("%d/%m/%Y")
                return True, formatted_date, None
                
            except ValueError:
                continue
        
        return False, date_str, f"Invalid date format. Use DD/MM/YYYY, DD-MM-YYYY, or DD.MM.YYYY"
    
    def validate_currency(self, currency_code: str) -> Tuple[bool, str, Optional[str]]:
        """Validate currency code"""
        if not currency_code:
            return False, "", "Currency is required"
        
        currency_upper = currency_code.upper().strip()
        
        if currency_upper not in self.SUPPORTED_CURRENCIES:
            return False, currency_upper, f"Unsupported currency. Use: {', '.join(self.SUPPORTED_CURRENCIES)}"
        
        return True, currency_upper, None
    
    def validate_isin(self, isin: str) -> Tuple[bool, str, Optional[str]]:
        """Validate ISIN code with check digit"""
        if not isin:
            return False, "", "ISIN is required"
        
        isin_clean = isin.upper().strip()
        
        # Basic format check
        if not self.ISIN_PATTERN.match(isin_clean):
            return False, isin_clean, "ISIN must be 12 characters: 2 letters + 9 alphanumeric + 1 check digit"
        
        # ISIN check digit validation
        if not self._validate_isin_check_digit(isin_clean):
            return False, isin_clean, "Invalid ISIN check digit"
        
        return True, isin_clean, None
    
    def _validate_isin_check_digit(self, isin: str) -> bool:
        """Validate ISIN check digit using modulus 10 algorithm"""
        try:
            # Convert letters to numbers (A=10, B=11, ..., Z=35)
            numeric_string = ""
            for char in isin[:-1]:  # Exclude check digit
                if char.isalpha():
                    numeric_string += str(ord(char) - ord('A') + 10)
                else:
                    numeric_string += char
            
            # Apply modulus 10 algorithm
            total = 0
            for i, digit in enumerate(reversed(numeric_string)):
                n = int(digit)
                if i % 2 == 0:  # Every second digit from right
                    n *= 2
                    if n > 9:
                        n = n // 10 + n % 10
                total += n
            
            check_digit = (10 - (total % 10)) % 10
            return check_digit == int(isin[-1])
            
        except (ValueError, IndexError):
            return False
    
    def validate_amount(self, amount: Any, field_name: str = "amount") -> Tuple[bool, str, Optional[str]]:
        """Validate and format monetary amounts"""
        if not amount:
            return False, "", f"{field_name.capitalize()} is required"
        
        try:
            # Handle string input with Belgian formatting
            if isinstance(amount, str):
                # Remove thousands separators and replace decimal separator
                amount_clean = amount.replace(self.BELGIAN_THOUSANDS_SEPARATOR, "")
                amount_clean = amount_clean.replace(self.BELGIAN_DECIMAL_SEPARATOR, ".")
                amount_decimal = Decimal(amount_clean)
            else:
                amount_decimal = Decimal(str(amount))
            
            # Validate positive amount
            if amount_decimal <= 0:
                return False, str(amount), f"{field_name.capitalize()} must be positive"
            
            # Validate reasonable range for stock transactions
            if amount_decimal > Decimal("1000000"):  # 1 million limit
                return False, str(amount), f"{field_name.capitalize()} exceeds maximum limit (1,000,000)"
            
            # Format with Belgian conventions (2 decimal places)
            formatted = amount_decimal.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
            formatted_str = str(formatted).replace(".", self.BELGIAN_DECIMAL_SEPARATOR)
            
            return True, formatted_str, None
            
        except (ValueError, TypeError):
            return False, str(amount), f"Invalid {field_name} format. Use numbers with optional decimal places"
    
    def validate_quantity(self, quantity: Any) -> Tuple[bool, str, Optional[str]]:
        """Validate share quantity"""
        if not quantity:
            return False, "", "Quantity is required"
        
        try:
            # Convert to integer (shares should be whole numbers)
            if isinstance(quantity, str):
                quantity_clean = quantity.replace(self.BELGIAN_THOUSANDS_SEPARATOR, "")
                quantity_int = int(float(quantity_clean))
            else:
                quantity_int = int(float(quantity))
            
            if quantity_int <= 0:
                return False, str(quantity), "Quantity must be positive"
            
            if quantity_int > 1000000:  # 1 million shares limit
                return False, str(quantity), "Quantity exceeds maximum limit (1,000,000)"
            
            # Format with thousands separators
            formatted = f"{quantity_int:,}".replace(",", self.BELGIAN_THOUSANDS_SEPARATOR)
            
            return True, formatted, None
            
        except (ValueError, TypeError):
            return False, str(quantity), "Invalid quantity format. Use whole numbers"
    
    def validate_transaction_type(self, transaction_type: str) -> Tuple[bool, str, Optional[str]]:
        """Validate transaction type"""
        if not transaction_type:
            return False, "", "Transaction type is required"
        
        type_upper = transaction_type.upper().strip()
        
        if type_upper not in self.TRANSACTION_TYPES:
            return False, type_upper, f"Invalid transaction type. Use: {', '.join(self.TRANSACTION_TYPES)}"
        
        return True, type_upper, None
    
    def convert_currency_to_eur(self, amount: Decimal, from_currency: str) -> Decimal:
        """Convert amount to EUR using exchange rates"""
        if from_currency.upper() == "EUR":
            return amount
        
        rate = self.exchange_rates.get(from_currency.upper())
        if not rate:
            raise ValidationError(f"No exchange rate available for {from_currency}")
        
        eur_amount = amount * Decimal(str(rate))
        return eur_amount.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
    
    def calculate_tax_base(self, transaction_data: Dict[str, Any]) -> Dict[str, Any]:
        """Calculate tax base amounts for Belgian tax reporting"""
        try:
            price = Decimal(str(transaction_data.get('price', 0)))
            quantity = int(transaction_data.get('quantity', 0))
            currency = transaction_data.get('currency', 'EUR')
            transaction_type = transaction_data.get('transaction_type', '').upper()
            
            # Calculate gross amount
            gross_amount = price * quantity
            
            # Convert to EUR if needed
            gross_amount_eur = self.convert_currency_to_eur(gross_amount, currency)
            
            # Calculate tax implications (simplified)
            results = {
                'gross_amount_original': str(gross_amount),
                'gross_amount_eur': str(gross_amount_eur),
                'currency_conversion_rate': self.exchange_rates.get(currency.upper(), 1.0),
                'taxable_event': transaction_type in ['SELL', 'DIVIDEND']
            }
            
            # Add Belgian stock transaction tax (0.35% for Belgian stocks, 1.32% for others)
            if transaction_type in ['BUY', 'SELL']:
                # Simplified - assume non-Belgian stocks for higher rate
                tax_rate = Decimal('0.0132')  # 1.32%
                transaction_tax = gross_amount_eur * tax_rate
                transaction_tax = transaction_tax.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
                
                results['transaction_tax_eur'] = str(transaction_tax)
                results['tax_rate_applied'] = '1.32%'
            
            return results
            
        except Exception as e:
            raise ValidationError(f"Error calculating tax base: {str(e)}")


class FormFieldPopulator:
    """Handles population of individual form fields with validation and transformation"""
    
    def __init__(self):
        self.validator = BelgianTaxValidator()
        self.field_processors = {
            'transaction_date': self._process_date,
            'settlement_date': self._process_date,
            'price': self._process_price,
            'quantity': self._process_quantity,
            'currency': self._process_currency,
            'isin': self._process_isin,
            'transaction_type': self._process_transaction_type,
            'broker': self._process_broker,
            'exchange': self._process_exchange,
            'fees': self._process_amount,
            'total_amount': self._process_amount,
        }
    
    def populate_field(self, field_name: str, value: Any, field_mapping: FieldMapping) -> PopulatedField:
        """Populate a single field with validation and transformation"""
        
        # Initialize result
        result = PopulatedField(
            field_name=field_name,
            original_value=value,
            formatted_value=str(value) if value is not None else "",
            mapping_used=field_mapping
        )
        
        try:
            # Apply field-specific processing
            processor = self.field_processors.get(field_name, self._process_default)
            success, formatted_value, error = processor(value)
            
            result.validation_passed = success
            result.formatted_value = formatted_value
            
            if error:
                result.validation_errors.append(error)
            
            # Apply mapping validation patterns if specified
            if field_mapping.validation_pattern and success:
                pattern_success, pattern_error = self._apply_validation_pattern(
                    formatted_value, field_mapping.validation_pattern
                )
                if not pattern_success:
                    result.validation_passed = False
                    result.validation_errors.append(pattern_error)
            
            # Apply transformations if specified
            if field_mapping.transformation and result.validation_passed:
                result.formatted_value = self._apply_transformation(
                    result.formatted_value, field_mapping.transformation
                )
                result.transformation_applied = field_mapping.transformation
            
        except Exception as e:
            result.validation_passed = False
            result.validation_errors.append(f"Processing error: {str(e)}")
        
        return result
    
    def _process_date(self, value: Any) -> Tuple[bool, str, Optional[str]]:
        """Process date fields"""
        return self.validator.validate_date(value)
    
    def _process_price(self, value: Any) -> Tuple[bool, str, Optional[str]]:
        """Process price fields"""
        return self.validator.validate_amount(value, "price")
    
    def _process_quantity(self, value: Any) -> Tuple[bool, str, Optional[str]]:
        """Process quantity fields"""
        return self.validator.validate_quantity(value)
    
    def _process_currency(self, value: Any) -> Tuple[bool, str, Optional[str]]:
        """Process currency fields"""
        return self.validator.validate_currency(value)
    
    def _process_isin(self, value: Any) -> Tuple[bool, str, Optional[str]]:
        """Process ISIN fields"""
        return self.validator.validate_isin(value)
    
    def _process_transaction_type(self, value: Any) -> Tuple[bool, str, Optional[str]]:
        """Process transaction type fields"""
        return self.validator.validate_transaction_type(value)
    
    def _process_broker(self, value: Any) -> Tuple[bool, str, Optional[str]]:
        """Process broker fields"""
        if not value:
            return False, "", "Broker is required"
        
        broker_str = str(value).strip()
        
        # Check if broker is in known list
        if broker_str not in self.validator.BELGIAN_BROKERS:
            # Allow unknown brokers but add warning
            return True, broker_str, f"Unknown broker. Known brokers: {', '.join(self.validator.BELGIAN_BROKERS[:5])}"
        
        return True, broker_str, None
    
    def _process_exchange(self, value: Any) -> Tuple[bool, str, Optional[str]]:
        """Process exchange fields"""
        if not value:
            return False, "", "Exchange is required"
        
        exchange_str = str(value).upper().strip()
        
        # Common exchanges
        known_exchanges = ["NASDAQ", "NYSE", "LSE", "EURONEXT", "XETRA", "TSE"]
        
        if exchange_str not in known_exchanges:
            return True, exchange_str, f"Unknown exchange. Common exchanges: {', '.join(known_exchanges[:5])}"
        
        return True, exchange_str, None
    
    def _process_amount(self, value: Any) -> Tuple[bool, str, Optional[str]]:
        """Process general amount fields"""
        return self.validator.validate_amount(value, "amount")
    
    def _process_default(self, value: Any) -> Tuple[bool, str, Optional[str]]:
        """Default processing for unspecified fields"""
        if value is None:
            return True, "", None
        
        # Simple string conversion with basic validation
        str_value = str(value).strip()
        
        # Check for reasonable length
        if len(str_value) > 500:
            return False, str_value, "Field value too long (max 500 characters)"
        
        return True, str_value, None
    
    def _apply_validation_pattern(self, value: str, pattern: ValidationPattern) -> Tuple[bool, Optional[str]]:
        """Apply validation pattern from field mapping"""
        if pattern == ValidationPattern.REQUIRED:
            if not value or not value.strip():
                return False, "Field is required"
        
        elif pattern == ValidationPattern.NUMERIC:
            try:
                float(value.replace(",", "."))
            except ValueError:
                return False, "Field must be numeric"
        
        elif pattern == ValidationPattern.DATE:
            success, _, error = self.validator.validate_date(value)
            if not success:
                return False, error
        
        elif pattern == ValidationPattern.CURRENCY:
            success, _, error = self.validator.validate_currency(value)
            if not success:
                return False, error
        
        elif pattern == ValidationPattern.ISIN:
            success, _, error = self.validator.validate_isin(value)
            if not success:
                return False, error
        
        return True, None
    
    def _apply_transformation(self, value: str, transformation: str) -> str:
        """Apply transformation to field value"""
        if transformation == "uppercase":
            return value.upper()
        elif transformation == "lowercase":
            return value.lower()
        elif transformation == "trim":
            return value.strip()
        elif transformation == "remove_spaces":
            return value.replace(" ", "")
        elif transformation == "format_currency":
            # Apply Belgian currency formatting
            try:
                # Convert to decimal and back for consistent formatting
                decimal_value = Decimal(value.replace(",", "."))
                formatted = decimal_value.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
                return str(formatted).replace(".", ",")
            except:
                return value
        else:
            return value


class FormPopulator:
    """Main form populator that orchestrates field population and validation"""
    
    def __init__(self, form_mapping: FormMapping):
        self.form_mapping = form_mapping
        self.field_populator = FormFieldPopulator()
        self.validator = BelgianTaxValidator()
    
    def populate_form(self, transaction_data: Dict[str, Any]) -> Dict[str, PopulatedField]:
        """Populate all form fields from transaction data"""
        populated_fields = {}
        
        # Calculate additional tax fields if needed
        try:
            tax_calculations = self.validator.calculate_tax_base(transaction_data)
            # Add calculated fields to transaction data
            enhanced_data = {**transaction_data, **tax_calculations}
        except Exception as e:
            # Use original data if calculation fails
            enhanced_data = transaction_data
        
        # Process each field mapping
        for field_name, field_mapping in self.form_mapping.field_mappings.items():
            # Get value from transaction data
            value = enhanced_data.get(field_name)
            
            # Populate field
            populated_field = self.field_populator.populate_field(
                field_name, value, field_mapping
            )
            
            populated_fields[field_name] = populated_field
        
        return populated_fields
    
    def create_automation_actions(self, populated_fields: Dict[str, PopulatedField]) -> List[AutomationAction]:
        """Create automation actions from populated fields"""
        actions = []
        execution_order = 1
        
        # Sort fields by dependency order if specified in mapping
        sorted_fields = self._sort_fields_by_priority(populated_fields)
        
        for field_name, populated_field in sorted_fields:
            if not populated_field.validation_passed:
                # Skip invalid fields but log the error
                continue
            
            if not populated_field.formatted_value.strip():
                # Skip empty fields
                continue
            
            # Create fill field action
            action = AutomationAction(
                action_id=f"fill_{field_name}",
                action_type=ActionType.FILL_FIELD,
                target_field=field_name,
                target_value=populated_field.formatted_value,
                description=f"Fill {field_name}: {populated_field.formatted_value}",
                execution_order=execution_order,
                is_critical=populated_field.mapping_used.required,
                timeout_ms=populated_field.mapping_used.wait_timeout or 10000,
                retry_count=3
            )
            
            actions.append(action)
            execution_order += 1
        
        # Add validation actions for critical fields
        for field_name, populated_field in sorted_fields:
            if populated_field.mapping_used.required and populated_field.validation_passed:
                validation_action = AutomationAction(
                    action_id=f"validate_{field_name}",
                    action_type=ActionType.VALIDATE_FIELD,
                    target_field=field_name,
                    target_value=populated_field.formatted_value,
                    description=f"Validate {field_name}",
                    execution_order=execution_order,
                    is_critical=False,
                    depends_on=[f"fill_{field_name}"]
                )
                
                actions.append(validation_action)
                execution_order += 1
        
        return actions
    
    def _sort_fields_by_priority(self, populated_fields: Dict[str, PopulatedField]) -> List[Tuple[str, PopulatedField]]:
        """Sort fields by filling priority"""
        # Define priority order for Belgian tax forms
        priority_order = [
            'transaction_date',
            'transaction_type', 
            'isin',
            'quantity',
            'price',
            'currency',
            'broker',
            'exchange',
            'fees',
            'total_amount'
        ]
        
        # Sort by priority, then alphabetically
        def sort_key(item):
            field_name, _ = item
            try:
                priority = priority_order.index(field_name)
            except ValueError:
                priority = 999  # Unknown fields go last
            return (priority, field_name)
        
        return sorted(populated_fields.items(), key=sort_key)
    
    def validate_all_fields(self, populated_fields: Dict[str, PopulatedField]) -> Dict[str, Any]:
        """Validate all populated fields and return summary"""
        validation_summary = {
            'total_fields': len(populated_fields),
            'valid_fields': 0,
            'invalid_fields': 0,
            'empty_fields': 0,
            'required_fields_missing': [],
            'validation_errors': {},
            'warnings': []
        }
        
        for field_name, populated_field in populated_fields.items():
            if not populated_field.formatted_value.strip():
                validation_summary['empty_fields'] += 1
                if populated_field.mapping_used.required:
                    validation_summary['required_fields_missing'].append(field_name)
            elif populated_field.validation_passed:
                validation_summary['valid_fields'] += 1
                # Add warnings for non-critical validation issues
                if populated_field.validation_errors:
                    validation_summary['warnings'].extend([
                        f"{field_name}: {error}" for error in populated_field.validation_errors
                    ])
            else:
                validation_summary['invalid_fields'] += 1
                validation_summary['validation_errors'][field_name] = populated_field.validation_errors
        
        # Overall validation status
        validation_summary['is_valid'] = (
            validation_summary['invalid_fields'] == 0 and
            len(validation_summary['required_fields_missing']) == 0
        )
        
        return validation_summary
    
    def get_completion_percentage(self, populated_fields: Dict[str, PopulatedField]) -> float:
        """Calculate form completion percentage"""
        if not populated_fields:
            return 0.0
        
        filled_fields = sum(
            1 for field in populated_fields.values()
            if field.formatted_value.strip() and field.validation_passed
        )
        
        return (filled_fields / len(populated_fields)) * 100


def create_belgian_stock_form_populator() -> FormPopulator:
    """Create a form populator configured for Belgian stock transaction forms"""
    from models.form_mapping import FieldSelector, FieldMapping, FormMapping, SelectorType, ValidationPattern
    
    # Create field mappings for Belgian stock transaction form
    field_mappings = {
        'transaction_date': FieldMapping(
            field_name='transaction_date',
            selectors=[
                FieldSelector(SelectorType.ID, 'transaction-date'),
                FieldSelector(SelectorType.NAME, 'transactionDate'),
                FieldSelector(SelectorType.CSS, 'input[name="date"]')
            ],
            required=True,
            validation_pattern=ValidationPattern.DATE,
            transformation='trim'
        ),
        'transaction_type': FieldMapping(
            field_name='transaction_type',
            selectors=[
                FieldSelector(SelectorType.ID, 'transaction-type'),
                FieldSelector(SelectorType.NAME, 'transactionType'),
                FieldSelector(SelectorType.CSS, 'select[name="type"]')
            ],
            required=True,
            transformation='uppercase'
        ),
        'isin': FieldMapping(
            field_name='isin',
            selectors=[
                FieldSelector(SelectorType.ID, 'isin-code'),
                FieldSelector(SelectorType.NAME, 'isin'),
                FieldSelector(SelectorType.CSS, 'input[data-field="isin"]')
            ],
            required=True,
            validation_pattern=ValidationPattern.ISIN,
            transformation='uppercase'
        ),
        'quantity': FieldMapping(
            field_name='quantity',
            selectors=[
                FieldSelector(SelectorType.ID, 'share-quantity'),
                FieldSelector(SelectorType.NAME, 'quantity'),
                FieldSelector(SelectorType.CSS, 'input[type="number"][name*="qty"]')
            ],
            required=True,
            validation_pattern=ValidationPattern.NUMERIC
        ),
        'price': FieldMapping(
            field_name='price',
            selectors=[
                FieldSelector(SelectorType.ID, 'share-price'),
                FieldSelector(SelectorType.NAME, 'price'),
                FieldSelector(SelectorType.CSS, 'input[name*="price"]')
            ],
            required=True,
            validation_pattern=ValidationPattern.NUMERIC,
            transformation='format_currency'
        ),
        'currency': FieldMapping(
            field_name='currency',
            selectors=[
                FieldSelector(SelectorType.ID, 'currency-code'),
                FieldSelector(SelectorType.NAME, 'currency'),
                FieldSelector(SelectorType.CSS, 'select[name="currency"]')
            ],
            required=True,
            validation_pattern=ValidationPattern.CURRENCY,
            transformation='uppercase'
        )
    }
    
    # Create form mapping
    form_mapping = FormMapping(
        mapping_id='belgian_stock_transaction_v1',
        form_name='Belgian Stock Transaction Form',
        target_url_pattern='*/tax/stock-transaction*',
        field_mappings=field_mappings,
        description='Standard Belgian tax form for stock transactions',
        version='1.0',
        supported_browsers=['chrome', 'firefox', 'edge']
    )
    
    return FormPopulator(form_mapping)


if __name__ == "__main__":
    # Example usage
    sample_transaction = {
        "transaction_date": "01/12/2024",
        "transaction_type": "BUY",
        "isin": "US0378331005",  # Apple Inc.
        "quantity": "100",
        "price": "150.25",
        "currency": "USD",
        "broker": "Interactive Brokers",
        "exchange": "NASDAQ"
    }
    
    # Create form populator
    populator = create_belgian_stock_form_populator()
    
    # Populate form fields
    populated_fields = populator.populate_form(sample_transaction)
    
    print("Form Population Results:")
    print("=" * 50)
    
    for field_name, field_result in populated_fields.items():
        print(f"\nField: {field_name}")
        print(f"  Original: {field_result.original_value}")
        print(f"  Formatted: {field_result.formatted_value}")
        print(f"  Valid: {field_result.validation_passed}")
        if field_result.validation_errors:
            print(f"  Errors: {', '.join(field_result.validation_errors)}")
        if field_result.transformation_applied:
            print(f"  Transform: {field_result.transformation_applied}")
    
    # Validate all fields
    validation_summary = populator.validate_all_fields(populated_fields)
    print(f"\nValidation Summary:")
    print(f"  Total fields: {validation_summary['total_fields']}")
    print(f"  Valid: {validation_summary['valid_fields']}")
    print(f"  Invalid: {validation_summary['invalid_fields']}")
    print(f"  Overall valid: {validation_summary['is_valid']}")
    print(f"  Completion: {populator.get_completion_percentage(populated_fields):.1f}%")
    
    # Create automation actions
    actions = populator.create_automation_actions(populated_fields)
    print(f"\nAutomation Actions: {len(actions)}")
    for action in actions[:5]:  # Show first 5
        print(f"  {action.action_id}: {action.description}")