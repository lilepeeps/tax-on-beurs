# Form Mappings Configuration

This directory contains Belgian tax form definitions, field mappings, validation rules, and automation configuration for the Belgian Tax Form Browser Automation system.

## Overview

Each JSON file in this directory represents a complete form definition for a specific Belgian tax form type. These mappings drive the browser automation system and ensure constitutional compliance with security and validation requirements.

## Available Forms

### 1. Income Tax (`income_tax.json`)
- **Form Type**: Personal Income Tax Return
- **Tax Year**: 2024
- **Description**: Complete mapping for Belgian personal income tax forms including personal information, income sources, deductions, and family situation
- **Key Features**:
  - Personal identification with Belgian national number validation
  - Multiple income source categories (employment, self-employment, investment)
  - Deduction calculations and validation
  - Family status and dependent information
  - Constitutional compliance: no auto-submission

### 2. VAT Return (`vat_return.json`)
- **Form Type**: Quarterly VAT Return
- **Description**: Comprehensive VAT return form mapping for businesses
- **Key Features**:
  - Company identification with VAT number validation
  - Domestic sales at different VAT rates (21%, 12%, 6%)
  - EU intra-community operations
  - International import/export operations
  - Automatic VAT calculation validation
  - Deductible VAT tracking

### 3. Corporate Tax (`corporate_tax.json`)
- **Form Type**: Annual Corporate Tax Return
- **Description**: Complete corporate tax return for Belgian companies
- **Key Features**:
  - Company registration details validation
  - Financial results and accounting period management
  - Revenue and expense categorization
  - Tax adjustments and deductions
  - Employment information tracking
  - Complex business logic validation

## Configuration Structure

Each form mapping file contains the following sections:

### 1. Form Metadata
```json
{
  "form_id": "unique_identifier",
  "form_name": "Human readable name",
  "description": "Form description",
  "tax_year": 2024,
  "form_version": "1.0",
  "language": "nl-BE"
}
```

### 2. Form URLs
- Base URL for the tax authority website
- Login URL for authentication
- Specific form URL for direct navigation

### 3. Authentication Requirements
- Primary authentication method (eID card)
- Alternative methods (itsme, token)
- Required documents

### 4. Field Mappings
Detailed mapping of data fields to HTML form elements:
- **Selector**: CSS selector for the form element
- **Type**: Input type (text, currency, select, date, etc.)
- **Required**: Whether the field is mandatory
- **Validation**: Format validation rules (regex patterns)
- **Description**: Human-readable field description

### 5. Validation Rules
- **Required Fields**: List of mandatory fields
- **Conditional Requirements**: Fields required based on other field values
- **Cross-Field Validation**: Business logic validation between fields
- **Calculation Validation**: Automatic calculation verification

### 6. Submission Flow
Step-by-step workflow for form completion:
- Authentication and login
- Form section completion
- Validation checkpoints
- Manual submission requirement (constitutional compliance)

### 7. Automation Settings
- Timeouts and retry attempts
- Screenshot and audit trail requirements
- Security restrictions
- Manual review requirements

### 8. Security Settings
- Allowed domains for navigation
- SSL verification requirements
- Data encryption settings
- Session timeout configuration

### 9. Test Data
Sample valid data for testing and validation purposes.

## Usage

These form mappings are consumed by:

1. **Browser Manager** (`backend/src/automation/browser_manager.py`)
   - Navigation and form interaction
   - Field identification and data entry
   - Validation and error handling

2. **Configuration System** (`backend/src/config/settings.py`)
   - Loading and parsing form definitions
   - Validation rule enforcement
   - Security policy implementation

3. **API Endpoints** (future implementation)
   - Form discovery and metadata
   - Validation and submission workflows
   - Audit trail and compliance reporting

## Constitutional Compliance

All form mappings enforce constitutional requirements:

1. **No Auto-Submission**: All forms require manual submission
2. **Audit Trail**: Complete logging of all automation actions
3. **Data Encryption**: Sensitive data protection requirements
4. **Localhost Only**: Restricted to localhost operation
5. **Manual Review**: Human verification required before submission

## Validation Features

### Belgian-Specific Validations
- **National Number**: 11-digit Belgian national registration number with modulo 97 check
- **VAT Number**: BE prefix followed by 10 digits with modulo 97 validation
- **Postal Code**: 4-digit Belgian postal codes
- **Company Number**: 10-digit Belgian company registration number

### Financial Validations
- Currency amount formatting (EUR with 2 decimal places)
- Reasonable value ranges for different field types
- Cross-field calculation verification
- Business logic consistency checks

### Date and Period Validations
- Date format validation (DD/MM/YYYY)
- Period consistency checks
- Tax year alignment
- Deadline compliance

## Extensibility

The form mapping system is designed for easy extension:

1. **New Forms**: Add new JSON files following the established structure
2. **Field Types**: Extend field type support in browser manager
3. **Validation Rules**: Add new validation patterns and business logic
4. **Automation Features**: Enhance automation capabilities while maintaining compliance

## Maintenance

Form mappings should be updated:
- **Annually**: For tax year changes and new regulations
- **As Needed**: When tax authority websites change
- **Version Control**: Maintain version history for compliance auditing
- **Testing**: Validate changes against real forms (in test environment)

## Security Considerations

- Form mappings contain no sensitive data (only field structure)
- Validation rules prevent injection attacks
- Selector specificity reduces automation brittleness
- Domain restrictions ensure safe navigation
- Constitutional compliance built into every form definition