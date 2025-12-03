/**
 * Belgian Tax Form Validation and Calculation Logic
 * 
 * Provides comprehensive client-side validation, Belgian tax calculation,
 * currency conversion, and form interaction for stock transaction data input.
 */

class BelgianTaxCalculator {
    constructor() {
        // Belgian stock transaction tax rates and caps
        this.taxRates = {
            'STOCK': {
                'BELGIAN': 0.0035,    // 0.35%
                'EUROPEAN': 0.0035,   // 0.35%
                'US': 0.0035,         // 0.35%
                'OTHER': 0.0035       // 0.35%
            },
            'ETF': {
                'BELGIAN': 0.0012,    // 0.12%
                'EUROPEAN': 0.0012,   // 0.12%
                'US': 0.0012,         // 0.12%
                'OTHER': 0.0012       // 0.12%
            },
            'BOND': {
                'BELGIAN': 0.0009,    // 0.09%
                'EUROPEAN': 0.0009,   // 0.09%
                'US': 0.0009,         // 0.09%
                'OTHER': 0.0009       // 0.09%
            },
            'WARRANT': {
                'BELGIAN': 0.0035,    // Default to stock rate
                'EUROPEAN': 0.0035,
                'US': 0.0035,
                'OTHER': 0.0035
            },
            'OTHER': {
                'BELGIAN': 0.0035,    // Default to stock rate
                'EUROPEAN': 0.0035,
                'US': 0.0035,
                'OTHER': 0.0035
            }
        };
        
        // Maximum tax amounts per instrument type
        this.taxCaps = {
            'STOCK': 1600,    // €1,600 maximum
            'ETF': 40,        // €40 maximum
            'BOND': 1300,     // €1,300 maximum
            'WARRANT': 1600,  // Default to stock cap
            'OTHER': 1600     // Default to stock cap
        };
        
        // Currency symbols for display
        this.currencySymbols = {
            'EUR': '€',
            'USD': '$',
            'GBP': '£',
            'CHF': 'Fr',
            'JPY': '¥',
            'CAD': 'C$',
            'AUD': 'A$',
            'SEK': 'kr',
            'NOK': 'kr',
            'DKK': 'kr'
        };
        
        // Exchange rate cache
        this.exchangeRateCache = new Map();
        this.exchangeRatePromises = new Map();
        
        // Last currency conversion source
        this.lastConversionSource = 'ECB';
    }
    
    /**
     * Calculate Belgian stock transaction tax
     */
    calculateTax(eurAmount, instrumentType, exchangeType, transactionType) {
        // No tax for dividend or other non-trading transactions
        if (!['BUY', 'SELL'].includes(transactionType)) {
            return {
                rate: 0,
                calculatedTax: 0,
                finalTax: 0,
                notes: `No Belgian stock transaction tax applies to ${transactionType} transactions`
            };
        }
        
        if (!instrumentType || !exchangeType || !eurAmount || eurAmount <= 0) {
            return {
                rate: 0,
                calculatedTax: 0,
                finalTax: 0,
                notes: 'Insufficient data for tax calculation'
            };
        }
        
        // Get tax rate
        const rate = this.taxRates[instrumentType]?.[exchangeType] || this.taxRates['OTHER']['OTHER'];
        
        // Calculate tax
        const calculatedTax = eurAmount * rate;
        
        // Apply cap
        const cap = this.taxCaps[instrumentType] || this.taxCaps['OTHER'];
        const finalTax = Math.min(calculatedTax, cap);
        
        const notes = calculatedTax > cap 
            ? `Tax capped at €${cap} (calculated: €${calculatedTax.toFixed(2)})`
            : `${(rate * 100).toFixed(2)}% on €${eurAmount.toFixed(2)}`;
        
        return {
            rate: rate,
            calculatedTax: calculatedTax,
            finalTax: finalTax,
            notes: notes
        };
    }
    
    /**
     * Get currency symbol for display
     */
    getCurrencySymbol(currency) {
        return this.currencySymbols[currency] || currency;
    }
    
    /**
     * Get exchange rate from cache or fetch from API
     */
    async getExchangeRate(fromCurrency, toCurrency = 'EUR', date = null) {
        if (fromCurrency === toCurrency) {
            return 1.0;
        }
        
        const cacheKey = `${fromCurrency}_${toCurrency}_${date || 'latest'}`;
        
        // Check cache first
        if (this.exchangeRateCache.has(cacheKey)) {
            return this.exchangeRateCache.get(cacheKey);
        }
        
        // Check if request is already in progress
        if (this.exchangeRatePromises.has(cacheKey)) {
            return await this.exchangeRatePromises.get(cacheKey);
        }
        
        // Create new request promise
        const ratePromise = this.fetchExchangeRate(fromCurrency, toCurrency, date);
        this.exchangeRatePromises.set(cacheKey, ratePromise);
        
        try {
            const rate = await ratePromise;
            this.exchangeRateCache.set(cacheKey, rate);
            this.exchangeRatePromises.delete(cacheKey);
            return rate;
        } catch (error) {
            this.exchangeRatePromises.delete(cacheKey);
            throw error;
        }
    }
    
    /**
     * Fetch exchange rate from backend API
     */
    async fetchExchangeRate(fromCurrency, toCurrency, date) {
        try {
            const params = new URLSearchParams({
                from: fromCurrency,
                to: toCurrency
            });
            
            if (date) {
                params.set('date', date);
            }
            
            const response = await fetch(`/api/v1/currency/exchange-rate?${params}`);
            
            if (!response.ok) {
                throw new Error(`HTTP ${response.status}: ${response.statusText}`);
            }
            
            const data = await response.json();
            this.lastConversionSource = data.source || 'ECB';
            
            return data.rate;
            
        } catch (error) {
            console.warn('Failed to fetch exchange rate from API, using fallback:', error);
            return this.getFallbackExchangeRate(fromCurrency, toCurrency);
        }
    }
    
    /**
     * Get fallback exchange rates for basic functionality
     */
    getFallbackExchangeRate(fromCurrency, toCurrency) {
        // Mock rates for demonstration (in real app, these would be recent rates)
        const fallbackRates = {
            'USD': 0.92,
            'GBP': 1.17,
            'CHF': 1.08,
            'JPY': 0.0062,
            'CAD': 0.68,
            'AUD': 0.61,
            'SEK': 0.084,
            'NOK': 0.086,
            'DKK': 0.134
        };
        
        this.lastConversionSource = 'Fallback';
        return fallbackRates[fromCurrency] || 1.0;
    }
    
    /**
     * Clear exchange rate cache
     */
    clearCache() {
        this.exchangeRateCache.clear();
        this.exchangeRatePromises.clear();
    }
}

class FormValidator {
    constructor() {
        this.validationRules = {
            'transaction-date': [
                { type: 'required', message: 'Transaction date is required' },
                { type: 'date-not-future', message: 'Transaction date cannot be in the future' },
                { type: 'date-not-too-old', message: 'Transaction date is older than 10 years', severity: 'warning' }
            ],
            'transaction-type': [
                { type: 'required', message: 'Transaction type is required' }
            ],
            'stock-symbol': [
                { type: 'required', message: 'Stock symbol is required' },
                { type: 'max-length', value: 20, message: 'Stock symbol must be 20 characters or less' }
            ],
            'instrument-name': [
                { type: 'required', message: 'Instrument name is required' }
            ],
            'instrument-type': [
                { type: 'required', message: 'Instrument type is required' }
            ],
            'exchange-name': [
                { type: 'required', message: 'Exchange name is required' }
            ],
            'exchange-type': [
                { type: 'required', message: 'Exchange type is required' }
            ],
            'quantity': [
                { type: 'required', message: 'Quantity is required' },
                { type: 'positive-number', message: 'Quantity must be greater than 0' }
            ],
            'price-per-share': [
                { type: 'required', message: 'Price per share is required' },
                { type: 'positive-number', message: 'Price must be greater than 0' }
            ],
            'original-currency': [
                { type: 'required', message: 'Currency is required' }
            ],
            'isin-code': [
                { type: 'isin-format', message: 'ISIN code must be 12 characters (2 letters + 9 alphanumeric + 1 digit)' }
            ],
            'mic-code': [
                { type: 'mic-format', message: 'MIC code must be exactly 4 uppercase letters' }
            ],
            'broker-fees': [
                { type: 'non-negative-number', message: 'Broker fees cannot be negative' }
            ],
            'transaction-fees': [
                { type: 'non-negative-number', message: 'Transaction fees cannot be negative' }
            ],
            'withholding-tax': [
                { type: 'percentage', message: 'Withholding tax must be between 0 and 100' }
            ]
        };
    }
    
    /**
     * Validate a single field
     */
    validateField(field) {
        const fieldId = field.id;
        const rules = this.validationRules[fieldId] || [];
        const value = field.value.trim();
        
        for (const rule of rules) {
            const result = this.applyValidationRule(rule, value, field);
            if (!result.isValid) {
                return {
                    isValid: false,
                    message: result.message,
                    severity: rule.severity || 'error'
                };
            }
        }
        
        return { isValid: true, message: '', severity: 'success' };
    }
    
    /**
     * Apply a specific validation rule
     */
    applyValidationRule(rule, value, field) {
        switch (rule.type) {
            case 'required':
                return {
                    isValid: value !== '',
                    message: rule.message
                };
                
            case 'max-length':
                return {
                    isValid: value.length <= rule.value,
                    message: rule.message
                };
                
            case 'positive-number':
                const num = parseFloat(value);
                return {
                    isValid: !isNaN(num) && num > 0,
                    message: rule.message
                };
                
            case 'non-negative-number':
                const nonNegNum = parseFloat(value);
                return {
                    isValid: value === '' || (!isNaN(nonNegNum) && nonNegNum >= 0),
                    message: rule.message
                };
                
            case 'percentage':
                const pct = parseFloat(value);
                return {
                    isValid: value === '' || (!isNaN(pct) && pct >= 0 && pct <= 100),
                    message: rule.message
                };
                
            case 'date-not-future':
                if (!value) return { isValid: true };
                const date = new Date(value);
                return {
                    isValid: date <= new Date(),
                    message: rule.message
                };
                
            case 'date-not-too-old':
                if (!value) return { isValid: true };
                const oldDate = new Date(value);
                const tenYearsAgo = new Date();
                tenYearsAgo.setFullYear(tenYearsAgo.getFullYear() - 10);
                return {
                    isValid: oldDate >= tenYearsAgo,
                    message: rule.message
                };
                
            case 'isin-format':
                if (!value) return { isValid: true };
                const isinPattern = /^[A-Z]{2}[A-Z0-9]{9}[0-9]$/;
                return {
                    isValid: isinPattern.test(value) && this.validateIsinChecksum(value),
                    message: rule.message
                };
                
            case 'mic-format':
                if (!value) return { isValid: true };
                const micPattern = /^[A-Z]{4}$/;
                return {
                    isValid: micPattern.test(value),
                    message: rule.message
                };
                
            default:
                return { isValid: true };
        }
    }
    
    /**
     * Validate ISIN checksum using mod-10 algorithm
     */
    validateIsinChecksum(isin) {
        try {
            let numericString = '';
            
            // Convert letters to numbers and build string
            for (let i = 0; i < isin.length - 1; i++) {
                const char = isin[i];
                if (char >= 'A' && char <= 'Z') {
                    numericString += (char.charCodeAt(0) - 65 + 10).toString();
                } else {
                    numericString += char;
                }
            }
            
            // Calculate check digit
            let total = 0;
            let doubleNext = numericString.length % 2 === 0;
            
            for (let i = numericString.length - 1; i >= 0; i--) {
                let digit = parseInt(numericString[i]);
                
                if (doubleNext) {
                    digit *= 2;
                    if (digit > 9) {
                        digit = Math.floor(digit / 10) + (digit % 10);
                    }
                }
                
                total += digit;
                doubleNext = !doubleNext;
            }
            
            const checkDigit = (10 - (total % 10)) % 10;
            return checkDigit.toString() === isin[isin.length - 1];
            
        } catch (error) {
            return false;
        }
    }
    
    /**
     * Validate entire form
     */
    validateForm(form) {
        const results = [];
        const fields = form.querySelectorAll('input[required], select[required]');
        
        fields.forEach(field => {
            const result = this.validateField(field);
            if (!result.isValid) {
                const label = field.closest('.form-field').querySelector('.form-label').textContent.trim();
                results.push({
                    field: field.id,
                    label: label.replace('*', '').trim(),
                    message: result.message,
                    severity: result.severity
                });
            }
        });
        
        return {
            isValid: results.length === 0,
            errors: results.filter(r => r.severity === 'error'),
            warnings: results.filter(r => r.severity === 'warning')
        };
    }
}

class TransactionFormManager {
    constructor() {
        this.calculator = new BelgianTaxCalculator();
        this.validator = new FormValidator();
        
        this.form = document.getElementById('transaction-form');
        this.progressFill = document.getElementById('progress-fill');
        this.progressText = document.getElementById('progress-text');
        this.validationSummary = document.getElementById('validation-summary');
        
        this.debounceTimers = new Map();
        
        this.initializeEventListeners();
        this.updateCurrencySymbols();
        this.calculateProgress();
    }
    
    initializeEventListeners() {
        // Real-time calculation triggers
        const calcTriggers = ['quantity', 'price-per-share', 'broker-fees', 'transaction-fees', 'original-currency'];
        calcTriggers.forEach(id => {
            const element = document.getElementById(id);
            if (element) {
                element.addEventListener('input', () => this.debounceCalculation());
                element.addEventListener('change', () => this.calculateTotals());
            }
        });
        
        // Tax calculation triggers
        const taxTriggers = ['instrument-type', 'exchange-type', 'transaction-type'];
        taxTriggers.forEach(id => {
            const element = document.getElementById(id);
            if (element) {
                element.addEventListener('change', () => this.calculateTotals());
            }
        });
        
        // Currency change updates
        document.getElementById('original-currency')?.addEventListener('change', () => {
            this.updateCurrencySymbols();
            this.calculateTotals();
        });
        
        // Form submission
        this.form.addEventListener('submit', (e) => this.handleSubmit(e));
        
        // Button handlers
        document.getElementById('btn-validate')?.addEventListener('click', () => this.validateFormAndShow());
        document.getElementById('btn-clear')?.addEventListener('click', () => this.clearForm());
        
        // Progress tracking
        const formInputs = this.form.querySelectorAll('input[required], select[required]');
        formInputs.forEach(input => {
            input.addEventListener('input', () => this.calculateProgress());
            input.addEventListener('change', () => this.calculateProgress());
        });
        
        // Real-time field validation
        const allInputs = this.form.querySelectorAll('input, select');
        allInputs.forEach(input => {
            input.addEventListener('blur', () => this.validateFieldAndShow(input));
            input.addEventListener('input', () => this.clearFieldErrors(input));
        });
        
        // Auto-uppercase for specific fields
        ['stock-symbol', 'isin-code', 'mic-code'].forEach(id => {
            const element = document.getElementById(id);
            if (element) {
                element.addEventListener('input', (e) => {
                    e.target.value = e.target.value.toUpperCase();
                });
            }
        });
    }
    
    debounceCalculation() {
        const debounceKey = 'calculation';
        
        if (this.debounceTimers.has(debounceKey)) {
            clearTimeout(this.debounceTimers.get(debounceKey));
        }
        
        const timer = setTimeout(() => {
            this.calculateTotals();
            this.debounceTimers.delete(debounceKey);
        }, 300);
        
        this.debounceTimers.set(debounceKey, timer);
    }
    
    updateCurrencySymbols() {
        const currency = document.getElementById('original-currency').value;
        const symbol = this.calculator.getCurrencySymbol(currency);
        
        // Update all currency symbols except EUR fields
        ['price-currency-symbol', 'broker-fees-currency-symbol', 
         'transaction-fees-currency-symbol', 'total-original-currency-symbol'].forEach(id => {
            const element = document.getElementById(id);
            if (element) element.textContent = symbol;
        });
    }
    
    async calculateTotals() {
        try {
            const quantity = parseFloat(document.getElementById('quantity').value) || 0;
            const price = parseFloat(document.getElementById('price-per-share').value) || 0;
            const brokerFees = parseFloat(document.getElementById('broker-fees').value) || 0;
            const transactionFees = parseFloat(document.getElementById('transaction-fees').value) || 0;
            const currency = document.getElementById('original-currency').value;
            
            // Clear fields if missing required data
            if (quantity <= 0 || price <= 0) {
                this.clearCalculatedFields();
                return;
            }
            
            // Calculate original currency total
            const subtotal = quantity * price;
            const totalWithFees = subtotal + brokerFees + transactionFees;
            document.getElementById('total-amount-original').value = totalWithFees.toFixed(2);
            
            // Handle currency conversion
            await this.updateExchangeRateAndConvert(totalWithFees, currency);
            
        } catch (error) {
            console.error('Calculation error:', error);
            this.showCalculationError();
        }
    }
    
    async updateExchangeRateAndConvert(originalAmount, currency) {
        const exchangeRateField = document.getElementById('exchange-rate');
        const totalEurField = document.getElementById('total-amount-eur');
        
        try {
            if (currency === 'EUR') {
                exchangeRateField.value = '1.0000';
                totalEurField.value = originalAmount.toFixed(2);
                this.calculateTax(originalAmount);
                return;
            }
            
            if (!currency) {
                this.clearEuroFields();
                return;
            }
            
            // Show loading state
            exchangeRateField.value = 'Loading...';
            totalEurField.value = 'Loading...';
            this.clearTaxFields();
            
            // Get exchange rate
            const rate = await this.calculator.getExchangeRate(currency, 'EUR');
            const eurAmount = originalAmount / rate;
            
            // Update fields
            exchangeRateField.value = rate.toFixed(4);
            totalEurField.value = eurAmount.toFixed(2);
            
            // Calculate tax
            this.calculateTax(eurAmount);
            
        } catch (error) {
            console.error('Exchange rate lookup failed:', error);
            exchangeRateField.value = 'Error';
            totalEurField.value = 'Error';
            this.clearTaxFields();
        }
    }
    
    calculateTax(eurAmount) {
        const instrumentType = document.getElementById('instrument-type').value;
        const exchangeType = document.getElementById('exchange-type').value;
        const transactionType = document.getElementById('transaction-type').value;
        
        if (!eurAmount || eurAmount <= 0) {
            this.clearTaxFields();
            return;
        }
        
        const taxResult = this.calculator.calculateTax(eurAmount, instrumentType, exchangeType, transactionType);
        
        // Update tax fields
        document.getElementById('applicable-tax-rate').value = (taxResult.rate * 100).toFixed(2);
        document.getElementById('calculated-tax').value = taxResult.calculatedTax.toFixed(2);
        document.getElementById('final-tax-amount').value = taxResult.finalTax.toFixed(2);
        
        // Update help text with calculation notes
        const helpElement = document.getElementById('final-tax-amount-help');
        if (helpElement) {
            helpElement.textContent = taxResult.notes;
        }
    }
    
    clearCalculatedFields() {
        ['total-amount-original', 'exchange-rate', 'total-amount-eur'].forEach(id => {
            document.getElementById(id).value = '';
        });
        this.clearTaxFields();
    }
    
    clearEuroFields() {
        ['exchange-rate', 'total-amount-eur'].forEach(id => {
            document.getElementById(id).value = '';
        });
        this.clearTaxFields();
    }
    
    clearTaxFields() {
        ['applicable-tax-rate', 'calculated-tax', 'final-tax-amount'].forEach(id => {
            document.getElementById(id).value = '';
        });
    }
    
    showCalculationError() {
        ['total-amount-original', 'exchange-rate', 'total-amount-eur'].forEach(id => {
            document.getElementById(id).value = 'Error';
        });
        this.clearTaxFields();
    }
    
    calculateProgress() {
        const requiredFields = this.form.querySelectorAll('input[required], select[required]');
        let completed = 0;
        
        requiredFields.forEach(field => {
            if (field.value.trim() !== '') {
                completed++;
            }
        });
        
        const progress = Math.round((completed / requiredFields.length) * 100);
        this.progressFill.style.width = `${progress}%`;
        this.progressText.textContent = `${progress}% completed`;
        
        return progress;
    }
    
    validateFieldAndShow(field) {
        const result = this.validator.validateField(field);
        this.updateFieldValidationUI(field, result);
        return result.isValid;
    }
    
    updateFieldValidationUI(field, result) {
        const fieldContainer = field.closest('.form-field');
        const errorElement = fieldContainer.querySelector('.form-error');
        
        // Update field classes
        field.classList.remove('error', 'success');
        fieldContainer.classList.remove('has-error');
        
        if (!result.isValid) {
            field.classList.add('error');
            fieldContainer.classList.add('has-error');
            if (errorElement) {
                errorElement.textContent = result.message;
            }
        } else if (field.value.trim()) {
            field.classList.add('success');
        }
        
        // Clear error message if valid
        if (result.isValid && errorElement) {
            errorElement.textContent = '';
        }
    }
    
    clearFieldErrors(field) {
        const fieldContainer = field.closest('.form-field');
        field.classList.remove('error');
        fieldContainer.classList.remove('has-error');
    }
    
    validateFormAndShow() {
        const result = this.validator.validateForm(this.form);
        this.showValidationSummary(result);
        return result.isValid;
    }
    
    showValidationSummary(validationResult, customMessage = null) {
        const summary = this.validationSummary;
        const title = document.getElementById('validation-title');
        const list = document.getElementById('validation-list');
        
        // Show the summary
        summary.style.display = 'block';
        
        if (customMessage) {
            title.textContent = customMessage.title;
            summary.className = 'validation-summary ' + (customMessage.type || 'info');
            list.innerHTML = customMessage.items.map(item => `<li>${item}</li>`).join('');
        } else if (validationResult.isValid) {
            title.textContent = 'Validation Successful';
            summary.className = 'validation-summary success';
            list.innerHTML = '<li>All required fields are completed correctly</li><li>Belgian tax calculation is ready</li>';
            
            // Auto-hide success messages
            setTimeout(() => {
                summary.style.display = 'none';
            }, 5000);
        } else {
            title.textContent = 'Validation Issues Found';
            summary.className = 'validation-summary error';
            
            const items = [];
            validationResult.errors.forEach(error => {
                items.push(`${error.label}: ${error.message}`);
            });
            validationResult.warnings.forEach(warning => {
                items.push(`⚠️ ${warning.label}: ${warning.message}`);
            });
            
            list.innerHTML = items.map(item => `<li>${item}</li>`).join('');
        }
    }
    
    async handleSubmit(event) {
        event.preventDefault();
        
        const submitButton = document.getElementById('btn-submit');
        const originalText = submitButton.innerHTML;
        
        try {
            // Validate form first
            const validationResult = this.validator.validateForm(this.form);
            if (!validationResult.isValid) {
                this.showValidationSummary(validationResult);
                return;
            }
            
            // Show loading state
            submitButton.innerHTML = '<span class="loading"></span> Saving...';
            submitButton.disabled = true;
            
            // Collect and prepare form data
            const formData = this.collectFormData();
            
            // Submit to API
            const response = await fetch('/api/v1/transactions/', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify(formData)
            });
            
            const result = await response.json();
            
            if (response.ok) {
                this.showValidationSummary(null, {
                    title: 'Transaction Saved Successfully',
                    type: 'success',
                    items: [
                        `Transaction ID: ${result.transaction.transaction_id}`,
                        `Final Belgian Tax Amount: €${result.transaction.final_tax_amount || '0.00'}`,
                        'Data ready for Belgian tax form automation',
                        `Validation Status: ${result.transaction.validation_status}`
                    ]
                });
                
                // Reset form after successful submission
                setTimeout(() => {
                    if (confirm('Transaction saved successfully. Would you like to clear the form for a new transaction?')) {
                        this.clearForm();
                    }
                }, 2000);
                
            } else {
                this.showValidationSummary(null, {
                    title: 'Submission Failed',
                    type: 'error',
                    items: [result.error || 'An unexpected error occurred']
                });
            }
            
        } catch (error) {
            console.error('Form submission error:', error);
            this.showValidationSummary(null, {
                title: 'Submission Error',
                type: 'error',
                items: ['Network error occurred. Please check your connection and try again.']
            });
            
        } finally {
            // Restore button state
            submitButton.innerHTML = originalText;
            submitButton.disabled = false;
        }
    }
    
    collectFormData() {
        const formData = new FormData(this.form);
        const data = Object.fromEntries(formData);
        
        // Convert numeric fields
        const numericFields = [
            'quantity', 'price_per_share', 'broker_fees', 
            'transaction_fees', 'withholding_tax'
        ];
        
        numericFields.forEach(field => {
            if (data[field]) {
                data[field] = parseFloat(data[field]);
            } else {
                data[field] = field === 'withholding_tax' ? 0 : null;
            }
        });
        
        // Add calculated values
        data.total_amount = parseFloat(document.getElementById('total-amount-eur').value) || null;
        data.exchange_rate = parseFloat(document.getElementById('exchange-rate').value) || null;
        data.exchange_rate_source = this.calculator.lastConversionSource;
        data.original_amount = parseFloat(document.getElementById('total-amount-original').value) || null;
        
        // Tax calculation results
        data.applicable_tax_rate = parseFloat(document.getElementById('applicable-tax-rate').value) || null;
        data.calculated_tax = parseFloat(document.getElementById('calculated-tax').value) || null;
        data.final_tax_amount = parseFloat(document.getElementById('final-tax-amount').value) || null;
        
        // Metadata
        data.data_source = 'manual';
        
        return data;
    }
    
    clearForm() {
        if (confirm('Are you sure you want to clear all form data?')) {
            this.form.reset();
            this.clearCalculatedFields();
            this.updateCurrencySymbols();
            this.calculateProgress();
            this.validationSummary.style.display = 'none';
            
            // Clear validation states
            this.form.querySelectorAll('.error, .success, .has-error').forEach(element => {
                element.classList.remove('error', 'success', 'has-error');
            });
            
            // Clear error messages
            this.form.querySelectorAll('.form-error').forEach(element => {
                element.textContent = '';
            });
            
            // Focus on first field
            const firstField = this.form.querySelector('input, select');
            if (firstField) {
                firstField.focus();
            }
        }
    }
    
    // Public API for external integrations
    getFormData() {
        return this.collectFormData();
    }
    
    setFormData(data) {
        Object.keys(data).forEach(key => {
            const field = this.form.querySelector(`[name="${key}"]`);
            if (field) {
                field.value = data[key];
            }
        });
        this.calculateTotals();
    }
    
    isFormValid() {
        return this.validator.validateForm(this.form).isValid;
    }
    
    clearCache() {
        this.calculator.clearCache();
    }
}

// Auto-initialize when DOM is ready
document.addEventListener('DOMContentLoaded', () => {
    window.transactionForm = new TransactionFormManager();
});

// Export for external use
if (typeof module !== 'undefined' && module.exports) {
    module.exports = { BelgianTaxCalculator, FormValidator, TransactionFormManager };
}