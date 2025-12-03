"""
FormMapping Model - Belgian Tax Form Field Mappings

This module defines the FormMapping model for storing and managing
form field mappings for Belgian tax forms with browser automation support.
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any
from datetime import datetime
from enum import Enum
import json


class SelectorType(Enum):
    """Types of element selectors supported"""
    CSS = "css"
    XPATH = "xpath"
    ID = "id"
    NAME = "name"
    TEXT = "text"
    PLACEHOLDER = "placeholder"


class FieldType(Enum):
    """Types of form fields"""
    TEXT = "text"
    NUMBER = "number"
    DATE = "date"
    SELECT = "select"
    CHECKBOX = "checkbox"
    RADIO = "radio"
    TEXTAREA = "textarea"
    FILE = "file"


class ValidationPattern(Enum):
    """Common validation patterns for Belgian tax forms"""
    ISIN = r"^[A-Z]{2}[A-Z0-9]{10}$"
    CURRENCY = r"^\d+(\.\d{2})?$"
    DATE_BE = r"^(\d{1,2})[\/\-\.](\d{1,2})[\/\-\.](\d{4})$"
    DATE_ISO = r"^\d{4}-\d{2}-\d{2}$"
    PERCENTAGE = r"^\d+(\.\d{1,4})?%?$"
    POSITIVE_NUMBER = r"^\d+(\.\d+)?$"


@dataclass
class FieldSelector:
    """Represents a single field selector with fallback options"""
    selector_type: SelectorType
    selector_value: str
    priority: int = 1
    timeout_ms: int = 5000
    is_fallback: bool = False
    description: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization"""
        return {
            'selector_type': self.selector_type.value,
            'selector_value': self.selector_value,
            'priority': self.priority,
            'timeout_ms': self.timeout_ms,
            'is_fallback': self.is_fallback,
            'description': self.description
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'FieldSelector':
        """Create from dictionary"""
        return cls(
            selector_type=SelectorType(data['selector_type']),
            selector_value=data['selector_value'],
            priority=data.get('priority', 1),
            timeout_ms=data.get('timeout_ms', 5000),
            is_fallback=data.get('is_fallback', False),
            description=data.get('description')
        )


@dataclass
class FieldMapping:
    """Represents a complete field mapping for Belgian tax forms"""
    field_name: str
    display_name: str
    field_type: FieldType
    selectors: List[FieldSelector]
    is_required: bool = False
    default_value: Optional[str] = None
    validation_pattern: Optional[str] = None
    transformation_rules: Optional[List[str]] = None
    conditional_logic: Optional[Dict[str, Any]] = None
    belgian_tax_field: Optional[str] = None
    help_text: Optional[str] = None
    
    def __post_init__(self):
        """Post-initialization validation"""
        if not self.selectors:
            raise ValueError(f"Field {self.field_name} must have at least one selector")
        
        # Sort selectors by priority
        self.selectors.sort(key=lambda x: x.priority)
    
    def get_primary_selector(self) -> FieldSelector:
        """Get the primary (highest priority) selector"""
        return self.selectors[0]
    
    def get_fallback_selectors(self) -> List[FieldSelector]:
        """Get all fallback selectors ordered by priority"""
        return [s for s in self.selectors if s.is_fallback]
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization"""
        return {
            'field_name': self.field_name,
            'display_name': self.display_name,
            'field_type': self.field_type.value,
            'selectors': [s.to_dict() for s in self.selectors],
            'is_required': self.is_required,
            'default_value': self.default_value,
            'validation_pattern': self.validation_pattern,
            'transformation_rules': self.transformation_rules,
            'conditional_logic': self.conditional_logic,
            'belgian_tax_field': self.belgian_tax_field,
            'help_text': self.help_text
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'FieldMapping':
        """Create from dictionary"""
        selectors = [FieldSelector.from_dict(s) for s in data['selectors']]
        
        return cls(
            field_name=data['field_name'],
            display_name=data['display_name'],
            field_type=FieldType(data['field_type']),
            selectors=selectors,
            is_required=data.get('is_required', False),
            default_value=data.get('default_value'),
            validation_pattern=data.get('validation_pattern'),
            transformation_rules=data.get('transformation_rules'),
            conditional_logic=data.get('conditional_logic'),
            belgian_tax_field=data.get('belgian_tax_field'),
            help_text=data.get('help_text')
        )


@dataclass
class FormMapping:
    """Complete form mapping for Belgian tax forms with browser automation"""
    form_id: str
    form_name: str
    form_version: str
    target_url_pattern: str
    field_mappings: List[FieldMapping]
    form_submit_selector: Optional[FieldSelector] = None
    form_reset_selector: Optional[FieldSelector] = None
    page_load_indicators: Optional[List[FieldSelector]] = None
    error_indicators: Optional[List[FieldSelector]] = None
    success_indicators: Optional[List[FieldSelector]] = None
    pre_fill_actions: Optional[List[Dict[str, Any]]] = None
    post_fill_actions: Optional[List[Dict[str, Any]]] = None
    browser_compatibility: Optional[List[str]] = None
    last_tested: Optional[datetime] = None
    is_active: bool = True
    notes: Optional[str] = None
    
    def __post_init__(self):
        """Post-initialization validation"""
        if not self.field_mappings:
            raise ValueError(f"Form {self.form_id} must have at least one field mapping")
        
        # Set default browser compatibility if not provided
        if self.browser_compatibility is None:
            self.browser_compatibility = ["chrome", "firefox", "edge"]
        
        # Set default page load indicators if not provided
        if self.page_load_indicators is None:
            self.page_load_indicators = [
                FieldSelector(SelectorType.CSS, "body", description="Page body loaded")
            ]
    
    def get_field_mapping(self, field_name: str) -> Optional[FieldMapping]:
        """Get field mapping by name"""
        for mapping in self.field_mappings:
            if mapping.field_name == field_name:
                return mapping
        return None
    
    def get_required_fields(self) -> List[FieldMapping]:
        """Get all required field mappings"""
        return [m for m in self.field_mappings if m.is_required]
    
    def get_belgian_tax_fields(self) -> List[FieldMapping]:
        """Get field mappings that correspond to Belgian tax fields"""
        return [m for m in self.field_mappings if m.belgian_tax_field]
    
    def validate_mapping(self) -> List[str]:
        """Validate the complete form mapping and return any errors"""
        errors = []
        
        # Check for duplicate field names
        field_names = [m.field_name for m in self.field_mappings]
        duplicates = set([name for name in field_names if field_names.count(name) > 1])
        if duplicates:
            errors.append(f"Duplicate field names found: {', '.join(duplicates)}")
        
        # Check for missing required Belgian tax fields
        required_belgian_fields = [
            'transaction_date', 'transaction_type', 'isin',
            'quantity', 'price', 'currency', 'exchange', 'broker'
        ]
        
        mapped_belgian_fields = [m.belgian_tax_field for m in self.field_mappings if m.belgian_tax_field]
        missing_fields = set(required_belgian_fields) - set(mapped_belgian_fields)
        if missing_fields:
            errors.append(f"Missing required Belgian tax field mappings: {', '.join(missing_fields)}")
        
        # Validate each field mapping
        for mapping in self.field_mappings:
            try:
                # Check for valid selectors
                if not mapping.selectors:
                    errors.append(f"Field {mapping.field_name} has no selectors")
                
                # Validate conditional logic if present
                if mapping.conditional_logic:
                    # Basic validation of conditional logic structure
                    if 'condition' not in mapping.conditional_logic:
                        errors.append(f"Field {mapping.field_name} conditional logic missing 'condition'")
                
            except Exception as e:
                errors.append(f"Field {mapping.field_name} validation error: {str(e)}")
        
        return errors
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization"""
        return {
            'form_id': self.form_id,
            'form_name': self.form_name,
            'form_version': self.form_version,
            'target_url_pattern': self.target_url_pattern,
            'field_mappings': [m.to_dict() for m in self.field_mappings],
            'form_submit_selector': self.form_submit_selector.to_dict() if self.form_submit_selector else None,
            'form_reset_selector': self.form_reset_selector.to_dict() if self.form_reset_selector else None,
            'page_load_indicators': [s.to_dict() for s in self.page_load_indicators] if self.page_load_indicators else None,
            'error_indicators': [s.to_dict() for s in self.error_indicators] if self.error_indicators else None,
            'success_indicators': [s.to_dict() for s in self.success_indicators] if self.success_indicators else None,
            'pre_fill_actions': self.pre_fill_actions,
            'post_fill_actions': self.post_fill_actions,
            'browser_compatibility': self.browser_compatibility,
            'last_tested': self.last_tested.isoformat() if self.last_tested else None,
            'is_active': self.is_active,
            'notes': self.notes
        }
    
    def to_json(self) -> str:
        """Convert to JSON string"""
        return json.dumps(self.to_dict(), indent=2)
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'FormMapping':
        """Create from dictionary"""
        field_mappings = [FieldMapping.from_dict(m) for m in data['field_mappings']]
        
        return cls(
            form_id=data['form_id'],
            form_name=data['form_name'],
            form_version=data['form_version'],
            target_url_pattern=data['target_url_pattern'],
            field_mappings=field_mappings,
            form_submit_selector=FieldSelector.from_dict(data['form_submit_selector']) if data.get('form_submit_selector') else None,
            form_reset_selector=FieldSelector.from_dict(data['form_reset_selector']) if data.get('form_reset_selector') else None,
            page_load_indicators=[FieldSelector.from_dict(s) for s in data['page_load_indicators']] if data.get('page_load_indicators') else None,
            error_indicators=[FieldSelector.from_dict(s) for s in data['error_indicators']] if data.get('error_indicators') else None,
            success_indicators=[FieldSelector.from_dict(s) for s in data['success_indicators']] if data.get('success_indicators') else None,
            pre_fill_actions=data.get('pre_fill_actions'),
            post_fill_actions=data.get('post_fill_actions'),
            browser_compatibility=data.get('browser_compatibility'),
            last_tested=datetime.fromisoformat(data['last_tested']) if data.get('last_tested') else None,
            is_active=data.get('is_active', True),
            notes=data.get('notes')
        )
    
    @classmethod
    def from_json(cls, json_str: str) -> 'FormMapping':
        """Create from JSON string"""
        data = json.loads(json_str)
        return cls.from_dict(data)
    
    @classmethod
    def from_file(cls, file_path: str) -> 'FormMapping':
        """Load form mapping from JSON file"""
        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        return cls.from_dict(data)
    
    def save_to_file(self, file_path: str) -> None:
        """Save form mapping to JSON file"""
        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(self.to_dict(), f, indent=2, ensure_ascii=False)


class FormMappingManager:
    """Manager class for handling multiple form mappings"""
    
    def __init__(self):
        self.mappings: Dict[str, FormMapping] = {}
    
    def add_mapping(self, mapping: FormMapping) -> None:
        """Add a form mapping"""
        errors = mapping.validate_mapping()
        if errors:
            raise ValueError(f"Invalid form mapping: {'; '.join(errors)}")
        
        self.mappings[mapping.form_id] = mapping
    
    def get_mapping(self, form_id: str) -> Optional[FormMapping]:
        """Get a form mapping by ID"""
        return self.mappings.get(form_id)
    
    def get_active_mappings(self) -> List[FormMapping]:
        """Get all active form mappings"""
        return [m for m in self.mappings.values() if m.is_active]
    
    def find_mapping_by_url(self, url: str) -> Optional[FormMapping]:
        """Find a form mapping that matches the given URL"""
        import re
        
        for mapping in self.get_active_mappings():
            if re.search(mapping.target_url_pattern, url):
                return mapping
        return None
    
    def load_mappings_from_directory(self, directory_path: str) -> int:
        """Load all form mappings from a directory"""
        import os
        import glob
        
        count = 0
        pattern = os.path.join(directory_path, "*.json")
        
        for file_path in glob.glob(pattern):
            try:
                mapping = FormMapping.from_file(file_path)
                self.add_mapping(mapping)
                count += 1
            except Exception as e:
                print(f"Error loading mapping from {file_path}: {e}")
        
        return count
    
    def validate_all_mappings(self) -> Dict[str, List[str]]:
        """Validate all loaded mappings and return errors by form_id"""
        errors_by_form = {}
        
        for form_id, mapping in self.mappings.items():
            errors = mapping.validate_mapping()
            if errors:
                errors_by_form[form_id] = errors
        
        return errors_by_form


# Helper functions for creating common field mappings

def create_text_field_mapping(
    field_name: str,
    display_name: str,
    css_selector: str,
    is_required: bool = False,
    belgian_tax_field: Optional[str] = None,
    validation_pattern: Optional[str] = None
) -> FieldMapping:
    """Helper to create a simple text field mapping"""
    selector = FieldSelector(SelectorType.CSS, css_selector)
    
    return FieldMapping(
        field_name=field_name,
        display_name=display_name,
        field_type=FieldType.TEXT,
        selectors=[selector],
        is_required=is_required,
        belgian_tax_field=belgian_tax_field,
        validation_pattern=validation_pattern
    )


def create_date_field_mapping(
    field_name: str,
    display_name: str,
    css_selector: str,
    is_required: bool = False,
    belgian_tax_field: Optional[str] = None
) -> FieldMapping:
    """Helper to create a date field mapping with Belgian date validation"""
    selector = FieldSelector(SelectorType.CSS, css_selector)
    
    return FieldMapping(
        field_name=field_name,
        display_name=display_name,
        field_type=FieldType.DATE,
        selectors=[selector],
        is_required=is_required,
        belgian_tax_field=belgian_tax_field,
        validation_pattern=ValidationPattern.DATE_BE.value,
        transformation_rules=["convert_to_belgian_date_format"]
    )


def create_number_field_mapping(
    field_name: str,
    display_name: str,
    css_selector: str,
    is_required: bool = False,
    belgian_tax_field: Optional[str] = None
) -> FieldMapping:
    """Helper to create a number field mapping"""
    selector = FieldSelector(SelectorType.CSS, css_selector)
    
    return FieldMapping(
        field_name=field_name,
        display_name=display_name,
        field_type=FieldType.NUMBER,
        selectors=[selector],
        is_required=is_required,
        belgian_tax_field=belgian_tax_field,
        validation_pattern=ValidationPattern.POSITIVE_NUMBER.value
    )


def create_select_field_mapping(
    field_name: str,
    display_name: str,
    css_selector: str,
    is_required: bool = False,
    belgian_tax_field: Optional[str] = None
) -> FieldMapping:
    """Helper to create a select field mapping"""
    selector = FieldSelector(SelectorType.CSS, css_selector)
    
    return FieldMapping(
        field_name=field_name,
        display_name=display_name,
        field_type=FieldType.SELECT,
        selectors=[selector],
        is_required=is_required,
        belgian_tax_field=belgian_tax_field
    )


# Example: Create a complete Belgian stock transaction form mapping
def create_belgian_stock_transaction_mapping() -> FormMapping:
    """Create a complete form mapping for Belgian stock transaction tax forms"""
    
    field_mappings = [
        create_date_field_mapping(
            "transaction_date", "Transaction Date", "#txn-date",
            is_required=True, belgian_tax_field="transaction_date"
        ),
        create_select_field_mapping(
            "transaction_type", "Transaction Type", "#txn-type",
            is_required=True, belgian_tax_field="transaction_type"
        ),
        create_text_field_mapping(
            "isin", "ISIN Code", "#isin-code",
            is_required=True, belgian_tax_field="isin",
            validation_pattern=ValidationPattern.ISIN.value
        ),
        create_number_field_mapping(
            "quantity", "Quantity", "#quantity",
            is_required=True, belgian_tax_field="quantity"
        ),
        create_number_field_mapping(
            "price", "Price", "#price",
            is_required=True, belgian_tax_field="price"
        ),
        create_select_field_mapping(
            "currency", "Currency", "#currency",
            is_required=True, belgian_tax_field="currency"
        ),
        create_text_field_mapping(
            "exchange", "Exchange", "#exchange",
            is_required=True, belgian_tax_field="exchange"
        ),
        create_text_field_mapping(
            "broker", "Broker", "#broker",
            is_required=True, belgian_tax_field="broker"
        ),
        create_number_field_mapping(
            "fees", "Transaction Fees", "#fees",
            belgian_tax_field="fees"
        )
    ]
    
    return FormMapping(
        form_id="belgian_stock_transaction_v1",
        form_name="Belgian Stock Transaction Tax Form",
        form_version="1.0",
        target_url_pattern=r".*tax\.gov\.be.*stock.*transaction.*",
        field_mappings=field_mappings,
        form_submit_selector=FieldSelector(SelectorType.CSS, "#submit-btn"),
        page_load_indicators=[
            FieldSelector(SelectorType.CSS, "#txn-form", description="Transaction form loaded")
        ],
        error_indicators=[
            FieldSelector(SelectorType.CSS, ".error-message", description="Error message displayed"),
            FieldSelector(SelectorType.CSS, ".validation-error", description="Validation error")
        ],
        success_indicators=[
            FieldSelector(SelectorType.CSS, ".success-message", description="Success message"),
            FieldSelector(SelectorType.CSS, "#confirmation", description="Confirmation page")
        ],
        browser_compatibility=["chrome", "firefox", "edge"],
        notes="Standard Belgian stock transaction tax form mapping"
    )


if __name__ == "__main__":
    # Example usage
    mapping = create_belgian_stock_transaction_mapping()
    
    # Validate the mapping
    errors = mapping.validate_mapping()
    if errors:
        print("Validation errors:")
        for error in errors:
            print(f"  - {error}")
    else:
        print("Form mapping is valid!")
    
    # Save to file
    mapping.save_to_file("belgian_stock_transaction_mapping.json")
    print("Mapping saved to file")