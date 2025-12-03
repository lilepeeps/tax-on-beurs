/**
 * DataForm.js - Form validation components for Belgian Tax Form Browser Automation
 * 
 * Provides comprehensive form validation, Belgian tax compliance checks,
 * and real-time field validation with accessibility support.
 */

/**
 * Belgian Tax Form Validator
 * Handles all validation logic for Belgian stock transaction tax forms
 */
class BelgianTaxFormValidator {
    constructor() {
        this.validationRules = {
            // Date validation
            transactionDate: {
                required: true,
                type: 'date',
                maxDate: new Date(), // Cannot be future date
                minDate: new Date('2020-01-01'), // Reasonable historical limit
                message: 'Transaction date must be a valid past date'
            },
            
            // ISIN validation
            isin: {
                required: true,
                pattern: /^[A-Z]{2}[A-Z0-9]{9}[0-9]$/,
                validator: this.validateISINChecksum.bind(this),
                message: 'ISIN must be valid 12-character code (e.g., BE0123456789)'
            },
            
            // Transaction type validation
            transactionType: {
                required: true,
                enum: ['BUY', 'SELL', 'DIVIDEND', 'SPLIT', 'MERGER', 'SPIN_OFF'],
                message: 'Please select a valid transaction type'
            },
            
            // Quantity validation
            quantity: {
                required: true,
                type: 'number',
                min: 0.000001,
                max: 999999999,
                decimals: 6,
                message: 'Quantity must be a positive number with up to 6 decimal places'
            },
            
            // Price validation
            price: {
                required: true,
                type: 'number',
                min: 0.01,
                max: 999999,
                decimals: 4,
                message: 'Price must be positive with up to 4 decimal places'
            },
            
            // Currency validation
            currency: {
                required: true,
                enum: ['EUR', 'USD', 'GBP', 'JPY', 'CHF', 'CAD', 'AUD', 'SEK', 'NOK', 'DKK'],
                message: 'Please select a valid currency'
            },
            
            // Exchange validation
            exchange: {
                required: true,
                minLength: 2,
                maxLength: 10,
                pattern: /^[A-Z]+$/,
                message: 'Exchange code must be 2-10 uppercase letters'
            },
            
            // Belgian broker validation
            broker: {
                required: false,
                maxLength: 100,
                message: 'Broker name must be less than 100 characters'
            },
            
            // Account number validation
            accountNumber: {
                required: false,
                maxLength: 50,
                pattern: /^[A-Z0-9\-\s]*$/,
                message: 'Account number can only contain letters, numbers, hyphens, and spaces'
            }
        };
        
        this.belgianTaxRates = {
            STOCK: 0.0035,    // 0.35%
            ETF: 0.0012,      // 0.12%
            BOND: 0.0009,     // 0.09%
            OTHER: 0.0035     // Default to stock rate
        };
        
        this.taxCaps = {
            STOCK: 1600,      // €1,600 cap for stocks
            ETF: 40,          // €40 cap for ETFs
            BOND: 1600,       // €1,600 cap for bonds
            OTHER: 1600       // Default cap
        };
    }
    
    /**
     * Validate ISIN checksum using Luhn algorithm
     */
    validateISINChecksum(isin) {
        if (!isin || isin.length !== 12) return false;
        
        // Convert letters to numbers (A=10, B=11, ..., Z=35)
        let digits = '';
        for (let i = 0; i < 11; i++) {
            const char = isin[i];
            if (char >= 'A' && char <= 'Z') {
                digits += (char.charCodeAt(0) - 'A'.charCodeAt(0) + 10);
            } else {
                digits += char;
            }
        }
        
        // Apply Luhn algorithm
        let sum = 0;
        let alternate = false;
        
        for (let i = digits.length - 1; i >= 0; i--) {
            let digit = parseInt(digits[i]);
            
            if (alternate) {
                digit *= 2;
                if (digit > 9) digit -= 9;
            }
            
            sum += digit;
            alternate = !alternate;
        }
        
        const checkDigit = (10 - (sum % 10)) % 10;
        return checkDigit === parseInt(isin[11]);
    }
    
    /**
     * Validate single field
     */
    validateField(fieldName, value) {
        const rule = this.validationRules[fieldName];
        if (!rule) return { valid: true };
        
        const errors = [];
        
        // Required validation
        if (rule.required && (!value || value.toString().trim() === '')) {
            errors.push(`${this.getFieldDisplayName(fieldName)} is required`);
            return { valid: false, errors };
        }
        
        // Skip other validations if field is empty and not required
        if (!value || value.toString().trim() === '') {
            return { valid: true };
        }
        
        // Type validation
        if (rule.type === 'number') {
            const numValue = parseFloat(value);
            if (isNaN(numValue)) {
                errors.push(`${this.getFieldDisplayName(fieldName)} must be a valid number`);
                return { valid: false, errors };
            }
            
            // Min/Max validation
            if (rule.min !== undefined && numValue < rule.min) {
                errors.push(`${this.getFieldDisplayName(fieldName)} must be at least ${rule.min}`);
            }
            if (rule.max !== undefined && numValue > rule.max) {
                errors.push(`${this.getFieldDisplayName(fieldName)} cannot exceed ${rule.max}`);
            }
            
            // Decimal places validation
            if (rule.decimals !== undefined) {
                const decimalPlaces = (value.toString().split('.')[1] || '').length;
                if (decimalPlaces > rule.decimals) {
                    errors.push(`${this.getFieldDisplayName(fieldName)} can have at most ${rule.decimals} decimal places`);
                }
            }
        }
        
        // Date validation
        if (rule.type === 'date') {
            const dateValue = new Date(value);
            if (isNaN(dateValue.getTime())) {
                errors.push(`${this.getFieldDisplayName(fieldName)} must be a valid date`);
                return { valid: false, errors };
            }
            
            if (rule.minDate && dateValue < rule.minDate) {
                errors.push(`${this.getFieldDisplayName(fieldName)} cannot be before ${rule.minDate.toDateString()}`);
            }
            if (rule.maxDate && dateValue > rule.maxDate) {
                errors.push(`${this.getFieldDisplayName(fieldName)} cannot be in the future`);
            }
        }
        
        // Pattern validation
        if (rule.pattern && !rule.pattern.test(value)) {
            errors.push(rule.message || `${this.getFieldDisplayName(fieldName)} format is invalid`);
        }
        
        // Enum validation
        if (rule.enum && !rule.enum.includes(value)) {
            errors.push(rule.message || `${this.getFieldDisplayName(fieldName)} must be one of: ${rule.enum.join(', ')}`);
        }
        
        // Length validation
        if (rule.minLength && value.length < rule.minLength) {
            errors.push(`${this.getFieldDisplayName(fieldName)} must be at least ${rule.minLength} characters`);
        }
        if (rule.maxLength && value.length > rule.maxLength) {
            errors.push(`${this.getFieldDisplayName(fieldName)} cannot exceed ${rule.maxLength} characters`);
        }
        
        // Custom validator
        if (rule.validator && !rule.validator(value)) {
            errors.push(rule.message || `${this.getFieldDisplayName(fieldName)} is invalid`);
        }
        
        return {
            valid: errors.length === 0,
            errors: errors
        };
    }
    
    /**
     * Validate entire form
     */
    validateForm(formData) {
        const results = {};
        let isValid = true;
        
        for (const [fieldName, value] of Object.entries(formData)) {
            const result = this.validateField(fieldName, value);
            results[fieldName] = result;
            if (!result.valid) isValid = false;
        }
        
        // Cross-field validation
        const crossValidation = this.validateCrossFields(formData);
        if (!crossValidation.valid) {
            isValid = false;
            results.crossField = crossValidation;
        }
        
        return {
            valid: isValid,
            fieldResults: results,
            summary: this.generateValidationSummary(results)
        };
    }
    
    /**
     * Cross-field validation (relationships between fields)
     */
    validateCrossFields(formData) {
        const errors = [];
        
        // Validate transaction amount
        if (formData.quantity && formData.price) {
            const amount = parseFloat(formData.quantity) * parseFloat(formData.price);
            if (amount > 10000000) { // 10M limit
                errors.push('Transaction amount cannot exceed €10,000,000');
            }
        }
        
        // Validate ISIN country code matches exchange (basic check)
        if (formData.isin && formData.exchange) {
            const countryCode = formData.isin.substring(0, 2);
            const exchangeCountryMapping = {
                'XBRU': 'BE', 'XAMS': 'NL', 'XPAR': 'FR', 'XETRA': 'DE',
                'LSE': 'GB', 'NYSE': 'US', 'NASDAQ': 'US'
            };
            
            const expectedCountry = exchangeCountryMapping[formData.exchange];
            if (expectedCountry && countryCode !== expectedCountry) {
                errors.push(`ISIN country code (${countryCode}) may not match exchange (${formData.exchange})`);
            }
        }
        
        return {
            valid: errors.length === 0,
            errors: errors
        };
    }
    
    /**
     * Generate validation summary
     */
    generateValidationSummary(results) {
        const summary = {
            totalFields: Object.keys(results).length,
            validFields: 0,
            invalidFields: 0,
            errors: [],
            warnings: []
        };
        
        for (const [fieldName, result] of Object.entries(results)) {
            if (result.valid) {
                summary.validFields++;
            } else {
                summary.invalidFields++;
                summary.errors.push(...result.errors);
            }
        }
        
        return summary;
    }
    
    /**
     * Calculate Belgian transaction tax
     */
    calculateBelgianTax(transactionData) {
        const { quantity, price, currency, instrumentType = 'STOCK' } = transactionData;
        
        if (!quantity || !price) return null;
        
        const amount = parseFloat(quantity) * parseFloat(price);
        const rate = this.belgianTaxRates[instrumentType] || this.belgianTaxRates.STOCK;
        const cap = this.taxCaps[instrumentType] || this.taxCaps.STOCK;
        
        let tax = amount * rate;
        
        // Apply cap
        if (tax > cap) tax = cap;
        
        // Convert to EUR if needed (simplified - in production, use real exchange rates)
        let taxEUR = tax;
        if (currency !== 'EUR') {
            // Placeholder - in production, fetch real exchange rates
            const exchangeRates = { USD: 0.85, GBP: 1.15, JPY: 0.0065 };
            const rate = exchangeRates[currency] || 1;
            taxEUR = tax * rate;
        }
        
        return {
            grossAmount: amount,
            taxRate: rate,
            taxAmount: tax,
            taxAmountEUR: taxEUR,
            taxCap: cap,
            currency: currency
        };
    }
    
    /**
     * Get display name for field
     */
    getFieldDisplayName(fieldName) {
        const displayNames = {
            transactionDate: 'Transaction Date',
            transactionType: 'Transaction Type',
            isin: 'ISIN Code',
            quantity: 'Quantity',
            price: 'Price',
            currency: 'Currency',
            exchange: 'Exchange',
            broker: 'Broker',
            accountNumber: 'Account Number'
        };
        
        return displayNames[fieldName] || fieldName;
    }
}

/**
 * Form Field Component
 * Individual form field with validation display
 */
class FormField {
    constructor(fieldName, fieldConfig) {
        this.fieldName = fieldName;
        this.config = fieldConfig;
        this.validator = new BelgianTaxFormValidator();
        this.element = null;
        this.errorElement = null;
        this.helpElement = null;
    }
    
    /**
     * Create form field HTML element
     */
    createElement() {
        const fieldDiv = document.createElement('div');
        fieldDiv.className = 'form-field flex flex-col';
        fieldDiv.setAttribute('data-field', this.fieldName);
        
        // Label
        const label = document.createElement('label');
        label.className = 'font-medium mb-2 text-dark flex items-center gap-1';
        label.setAttribute('for', this.fieldName);
        label.innerHTML = `
            ${this.config.label}
            ${this.config.required ? '<span class="text-error text-lg" aria-label="required">*</span>' : ''}
        `;
        
        // Input element
        this.element = this.createInputElement();
        
        // Help text
        if (this.config.help) {
            this.helpElement = document.createElement('div');
            this.helpElement.className = 'form-help';
            this.helpElement.textContent = this.config.help;
        }
        
        // Error element
        this.errorElement = document.createElement('div');
        this.errorElement.className = 'form-error';
        this.errorElement.setAttribute('role', 'alert');
        this.errorElement.style.display = 'none';
        
        // Assemble field
        fieldDiv.appendChild(label);
        fieldDiv.appendChild(this.element);
        if (this.helpElement) fieldDiv.appendChild(this.helpElement);
        fieldDiv.appendChild(this.errorElement);
        
        // Add event listeners
        this.addEventListeners();
        
        return fieldDiv;
    }
    
    /**
     * Create appropriate input element based on field type
     */
    createInputElement() {
        const { type = 'text', options, placeholder, className = '' } = this.config;
        
        let element;
        
        if (type === 'select') {
            element = document.createElement('select');
            element.className = `form-select ${className}`;
            
            // Add default option
            const defaultOption = document.createElement('option');
            defaultOption.value = '';
            defaultOption.textContent = placeholder || `Select ${this.config.label.toLowerCase()}`;
            element.appendChild(defaultOption);
            
            // Add options
            if (options) {
                options.forEach(option => {
                    const optionElement = document.createElement('option');
                    optionElement.value = option.value;
                    optionElement.textContent = option.label;
                    element.appendChild(optionElement);
                });
            }
        } else if (type === 'textarea') {
            element = document.createElement('textarea');
            element.className = `form-textarea ${className}`;
            element.rows = this.config.rows || 3;
        } else {
            element = document.createElement('input');
            element.type = type;
            element.className = `form-input ${className}`;
            
            if (placeholder) element.placeholder = placeholder;
            if (this.config.step) element.step = this.config.step;
            if (this.config.min !== undefined) element.min = this.config.min;
            if (this.config.max !== undefined) element.max = this.config.max;
        }
        
        element.id = this.fieldName;
        element.name = this.fieldName;
        if (this.config.required) element.required = true;
        
        return element;
    }
    
    /**
     * Add event listeners for validation
     */
    addEventListeners() {
        // Real-time validation on blur
        this.element.addEventListener('blur', () => {
            this.validate();
        });
        
        // Clear errors on focus
        this.element.addEventListener('focus', () => {
            this.clearError();
        });
        
        // Input validation for certain field types
        if (this.fieldName === 'isin') {
            this.element.addEventListener('input', (e) => {
                // Auto-uppercase ISIN
                e.target.value = e.target.value.toUpperCase();
            });
        }
        
        if (this.config.type === 'number') {
            this.element.addEventListener('input', (e) => {
                // Validate number format in real-time
                const value = e.target.value;
                if (value && isNaN(parseFloat(value))) {
                    this.showError(['Please enter a valid number']);
                } else {
                    this.clearError();
                }
            });
        }
    }
    
    /**
     * Validate field value
     */
    validate() {
        const value = this.getValue();
        const result = this.validator.validateField(this.fieldName, value);
        
        if (result.valid) {
            this.showSuccess();
            return true;
        } else {
            this.showError(result.errors);
            return false;
        }
    }
    
    /**
     * Get field value
     */
    getValue() {
        return this.element.value;
    }
    
    /**
     * Set field value
     */
    setValue(value) {
        this.element.value = value || '';
        this.clearError();
    }
    
    /**
     * Show validation error
     */
    showError(errors) {
        this.element.classList.remove('success');
        this.element.classList.add('error');
        this.errorElement.textContent = errors[0] || 'Invalid value';
        this.errorElement.style.display = 'block';
        
        const fieldContainer = this.element.closest('.form-field');
        fieldContainer.classList.add('has-error');
    }
    
    /**
     * Show validation success
     */
    showSuccess() {
        this.element.classList.remove('error');
        this.element.classList.add('success');
        this.clearError();
    }
    
    /**
     * Clear error state
     */
    clearError() {
        this.element.classList.remove('error', 'success');
        this.errorElement.style.display = 'none';
        
        const fieldContainer = this.element.closest('.form-field');
        fieldContainer.classList.remove('has-error');
    }
    
    /**
     * Set field as required
     */
    setRequired(required = true) {
        this.config.required = required;
        this.element.required = required;
        
        const label = this.element.closest('.form-field').querySelector('label');
        const requiredIndicator = label.querySelector('.text-error');
        
        if (required && !requiredIndicator) {
            label.innerHTML += ' <span class="text-error text-lg" aria-label="required">*</span>';
        } else if (!required && requiredIndicator) {
            requiredIndicator.remove();
        }
    }
    
    /**
     * Enable/disable field
     */
    setEnabled(enabled = true) {
        this.element.disabled = !enabled;
        
        const fieldContainer = this.element.closest('.form-field');
        if (enabled) {
            fieldContainer.classList.remove('disabled');
        } else {
            fieldContainer.classList.add('disabled');
        }
    }
}

/**
 * Form Manager
 * Manages the entire form with validation, submission, and Belgian tax calculations
 */
class BelgianTaxFormManager {
    constructor(formElement) {
        this.form = formElement;
        this.fields = new Map();
        this.validator = new BelgianTaxFormValidator();
        this.isSubmitting = false;
        this.taxCalculation = null;
        
        this.initializeForm();
    }
    
    /**
     * Initialize form with field configurations
     */
    initializeForm() {
        const fieldConfigs = {
            transactionDate: {
                type: 'date',
                label: 'Transaction Date',
                required: true,
                help: 'The date when the transaction occurred'
            },
            transactionType: {
                type: 'select',
                label: 'Transaction Type',
                required: true,
                help: 'Type of stock transaction',
                options: [
                    { value: 'BUY', label: 'Buy' },
                    { value: 'SELL', label: 'Sell' },
                    { value: 'DIVIDEND', label: 'Dividend' },
                    { value: 'SPLIT', label: 'Stock Split' },
                    { value: 'MERGER', label: 'Merger' },
                    { value: 'SPIN_OFF', label: 'Spin-off' }
                ]
            },
            isin: {
                type: 'text',
                label: 'ISIN Code',
                required: true,
                help: 'International Securities Identification Number (12 characters)',
                placeholder: 'e.g., BE0123456789',
                className: 'uppercase'
            },
            quantity: {
                type: 'number',
                label: 'Quantity',
                required: true,
                help: 'Number of shares/units',
                step: '0.000001',
                min: '0.000001'
            },
            price: {
                type: 'number',
                label: 'Price per Share',
                required: true,
                help: 'Price per share in the specified currency',
                step: '0.0001',
                min: '0.01'
            },
            currency: {
                type: 'select',
                label: 'Currency',
                required: true,
                help: 'Currency of the transaction',
                options: [
                    { value: 'EUR', label: 'EUR - Euro' },
                    { value: 'USD', label: 'USD - US Dollar' },
                    { value: 'GBP', label: 'GBP - British Pound' },
                    { value: 'JPY', label: 'JPY - Japanese Yen' },
                    { value: 'CHF', label: 'CHF - Swiss Franc' },
                    { value: 'CAD', label: 'CAD - Canadian Dollar' },
                    { value: 'AUD', label: 'AUD - Australian Dollar' }
                ]
            },
            exchange: {
                type: 'text',
                label: 'Exchange',
                required: true,
                help: 'Stock exchange where transaction occurred',
                placeholder: 'e.g., XBRU, XAMS, NYSE',
                className: 'uppercase'
            },
            broker: {
                type: 'text',
                label: 'Broker',
                required: false,
                help: 'Name of the broker (optional)',
                placeholder: 'e.g., KBC Securities'
            },
            accountNumber: {
                type: 'text',
                label: 'Account Number',
                required: false,
                help: 'Your account number with the broker (optional)',
                placeholder: 'Account reference'
            }
        };
        
        // Create form fields
        for (const [fieldName, config] of Object.entries(fieldConfigs)) {
            const field = new FormField(fieldName, config);
            this.fields.set(fieldName, field);
        }
        
        // Add form event listeners
        this.addFormEventListeners();
    }
    
    /**
     * Render form fields
     */
    renderFields(container) {
        container.innerHTML = '';
        
        // Group fields into sections
        const sections = [
            {
                title: 'Transaction Details',
                fields: ['transactionDate', 'transactionType']
            },
            {
                title: 'Instrument Information',
                fields: ['isin', 'exchange']
            },
            {
                title: 'Financial Details',
                fields: ['quantity', 'price', 'currency']
            },
            {
                title: 'Additional Information (Optional)',
                fields: ['broker', 'accountNumber']
            }
        ];
        
        sections.forEach((section, index) => {
            const sectionDiv = document.createElement('section');
            sectionDiv.className = 'form-section mb-8';
            
            const sectionHeader = document.createElement('div');
            sectionHeader.className = 'form-section-header';
            sectionHeader.innerHTML = `
                <h3 class="form-section-title flex items-center gap-3">
                    <span class="w-8 h-8 bg-secondary-blue rounded-full flex items-center justify-center text-white text-sm font-bold">${index + 2}</span>
                    ${section.title}
                </h3>
                <div class="belgian-flag-accent"></div>
            `;
            
            const fieldsContainer = document.createElement('div');
            fieldsContainer.className = section.fields.length > 2 ? 'grid grid-cols-2 gap-6' : 'grid grid-cols-1 gap-6';
            
            section.fields.forEach(fieldName => {
                const field = this.fields.get(fieldName);
                if (field) {
                    const fieldElement = field.createElement();
                    fieldsContainer.appendChild(fieldElement);
                }
            });
            
            sectionDiv.appendChild(sectionHeader);
            sectionDiv.appendChild(fieldsContainer);
            container.appendChild(sectionDiv);
        });
    }
    
    /**
     * Add form-level event listeners
     */
    addFormEventListeners() {
        // Form submission
        if (this.form) {
            this.form.addEventListener('submit', (e) => {
                e.preventDefault();
                this.handleSubmit();
            });
        }
        
        // Real-time tax calculation
        ['quantity', 'price', 'currency'].forEach(fieldName => {
            const field = this.fields.get(fieldName);
            if (field && field.element) {
                field.element.addEventListener('input', () => {
                    this.updateTaxCalculation();
                });
            }
        });
    }
    
    /**
     * Validate entire form
     */
    validateForm() {
        const formData = this.getFormData();
        const validationResult = this.validator.validateForm(formData);
        
        // Display field-level errors
        for (const [fieldName, result] of Object.entries(validationResult.fieldResults)) {
            const field = this.fields.get(fieldName);
            if (field) {
                if (result.valid) {
                    field.showSuccess();
                } else {
                    field.showError(result.errors);
                }
            }
        }
        
        // Display cross-field errors
        if (validationResult.fieldResults.crossField && !validationResult.fieldResults.crossField.valid) {
            this.showFormErrors(validationResult.fieldResults.crossField.errors);
        }
        
        return validationResult.valid;
    }
    
    /**
     * Get form data
     */
    getFormData() {
        const data = {};
        this.fields.forEach((field, fieldName) => {
            data[fieldName] = field.getValue();
        });
        return data;
    }
    
    /**
     * Set form data
     */
    setFormData(data) {
        this.fields.forEach((field, fieldName) => {
            if (data.hasOwnProperty(fieldName)) {
                field.setValue(data[fieldName]);
            }
        });
        
        this.updateTaxCalculation();
    }
    
    /**
     * Update tax calculation display
     */
    updateTaxCalculation() {
        const formData = this.getFormData();
        this.taxCalculation = this.validator.calculateBelgianTax(formData);
        
        // Dispatch custom event for tax calculation update
        if (this.form) {
            this.form.dispatchEvent(new CustomEvent('taxCalculationUpdate', {
                detail: this.taxCalculation
            }));
        }
    }
    
    /**
     * Handle form submission
     */
    async handleSubmit() {
        if (this.isSubmitting) return;
        
        this.isSubmitting = true;
        this.showSubmitting();
        
        try {
            // Validate form
            if (!this.validateForm()) {
                this.showFormErrors(['Please correct the errors above before submitting.']);
                return;
            }
            
            const formData = this.getFormData();
            
            // Dispatch form submission event
            const submitEvent = new CustomEvent('formSubmit', {
                detail: {
                    formData,
                    taxCalculation: this.taxCalculation
                },
                cancelable: true
            });
            
            if (this.form) {
                this.form.dispatchEvent(submitEvent);
            }
            
            // If not cancelled by event listener, continue with default submission
            if (!submitEvent.defaultPrevented) {
                await this.submitToAPI(formData);
            }
            
        } catch (error) {
            console.error('Form submission error:', error);
            this.showFormErrors(['An error occurred while submitting the form. Please try again.']);
        } finally {
            this.isSubmitting = false;
            this.hideSubmitting();
        }
    }
    
    /**
     * Submit to API (placeholder - to be implemented with actual API)
     */
    async submitToAPI(formData) {
        // This will be implemented when the API client is ready
        console.log('Form data to submit:', formData);
        console.log('Tax calculation:', this.taxCalculation);
        
        // Simulate API call
        await new Promise(resolve => setTimeout(resolve, 1000));
        
        this.showSuccess('Transaction saved successfully!');
    }
    
    /**
     * Show form errors
     */
    showFormErrors(errors) {
        // Implementation depends on where you want to show form-level errors
        console.error('Form errors:', errors);
    }
    
    /**
     * Show success message
     */
    showSuccess(message) {
        // Implementation depends on where you want to show success messages
        console.log('Success:', message);
    }
    
    /**
     * Show submitting state
     */
    showSubmitting() {
        const submitButton = this.form?.querySelector('[type="submit"]');
        if (submitButton) {
            submitButton.disabled = true;
            submitButton.textContent = 'Submitting...';
        }
    }
    
    /**
     * Hide submitting state
     */
    hideSubmitting() {
        const submitButton = this.form?.querySelector('[type="submit"]');
        if (submitButton) {
            submitButton.disabled = false;
            submitButton.textContent = 'Save Transaction';
        }
    }
    
    /**
     * Reset form
     */
    reset() {
        this.fields.forEach(field => {
            field.setValue('');
            field.clearError();
        });
        
        this.taxCalculation = null;
        this.updateTaxCalculation();
    }
    
    /**
     * Get validation summary
     */
    getValidationSummary() {
        const formData = this.getFormData();
        return this.validator.validateForm(formData);
    }
}

// Export classes for use in other modules
if (typeof module !== 'undefined' && module.exports) {
    module.exports = {
        BelgianTaxFormValidator,
        FormField,
        BelgianTaxFormManager
    };
} else {
    // Make available globally for browser use
    window.BelgianTaxFormValidator = BelgianTaxFormValidator;
    window.FormField = FormField;
    window.BelgianTaxFormManager = BelgianTaxFormManager;
}