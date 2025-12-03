/**
 * BelgianTaxValidator.js - Enhanced Belgian Tax Validation Requirements
 * 
 * Advanced validation for Belgian stock transaction tax compliance including
 * date format validation, currency conversion, and comprehensive tax calculations.
 */

/**
 * Belgian Tax Validation Service
 * Provides comprehensive validation for Belgian tax compliance requirements
 */
class BelgianTaxValidator {
    constructor() {
        // Belgian tax rates and caps (as of 2024)
        this.taxRates = {
            stocks: 0.0035,      // 0.35%
            etfs: 0.0012,        // 0.12%
            bonds: 0.0009,       // 0.09%
            warrants: 0.0035,    // 0.35%
            structured_products: 0.0035  // 0.35%
        };
        
        this.taxCaps = {
            stocks: 1600,        // €1,600
            etfs: 40,           // €40
            bonds: 1300,        // €1,300
            warrants: 1600,     // €1,600
            structured_products: 1600  // €1,600
        };
        
        // Minimum transaction amounts subject to tax
        this.minimumAmounts = {
            stocks: 1000,       // €1,000
            etfs: 1000,        // €1,000
            bonds: 1000,       // €1,000
            warrants: 1000,    // €1,000
            structured_products: 1000  // €1,000
        };
        
        // Exchange rates cache (in production, fetch from API)
        this.exchangeRates = {
            'EUR': 1.0,
            'USD': 0.85,
            'GBP': 1.15,
            'JPY': 0.0065,
            'CHF': 0.95,
            'CAD': 0.65,
            'SEK': 0.085,
            'NOK': 0.082,
            'DKK': 0.134,
            'PLN': 0.22,
            'CZK': 0.039,
            'HUF': 0.0025
        };
        
        // Supported date formats for Belgian tax reporting
        this.supportedDateFormats = [
            /^(\d{1,2})\/(\d{1,2})\/(\d{4})$/,     // DD/MM/YYYY (Belgian standard)
            /^(\d{4})-(\d{1,2})-(\d{1,2})$/,      // YYYY-MM-DD (ISO 8601)
            /^(\d{1,2})-(\d{1,2})-(\d{4})$/,      // DD-MM-YYYY
            /^(\d{1,2})\.(\d{1,2})\.(\d{4})$/     // DD.MM.YYYY
        ];
        
        // Tax-exempt transaction types
        this.taxExemptTypes = [
            'DIVIDEND',
            'SPLIT',
            'MERGER',
            'SPIN_OFF',
            'RIGHTS_ISSUE',
            'BONUS_ISSUE'
        ];
        
        // Belgian stock exchanges (for domestic vs foreign classification)
        this.belgianExchanges = [
            'EURONEXT BRUSSELS',
            'BRUSSELS',
            'BRU',
            'XBRU'
        ];
    }
    
    /**
     * Validate complete transaction for Belgian tax compliance
     */
    validateTransaction(transaction) {
        const errors = [];
        const warnings = [];
        const taxInfo = {};
        
        try {
            // 1. Date validation
            const dateValidation = this.validateTransactionDate(transaction.transaction_date, transaction.settlement_date);
            if (!dateValidation.isValid) {
                errors.push(...dateValidation.errors);
            }
            if (dateValidation.warnings) {
                warnings.push(...dateValidation.warnings);
            }
            
            // 2. ISIN validation with Belgian-specific rules
            const isinValidation = this.validateISIN(transaction.isin, transaction.exchange);
            if (!isinValidation.isValid) {
                errors.push(...isinValidation.errors);
            }
            if (isinValidation.warnings) {
                warnings.push(...isinValidation.warnings);
            }
            taxInfo.instrumentType = isinValidation.instrumentType;
            
            // 3. Currency and amount validation
            const amountValidation = this.validateAmount(transaction.quantity, transaction.price, transaction.currency);
            if (!amountValidation.isValid) {
                errors.push(...amountValidation.errors);
            }
            taxInfo.eurAmount = amountValidation.eurAmount;
            
            // 4. Tax calculation and validation
            if (errors.length === 0) {
                const taxCalculation = this.calculateBelgianTax(transaction, taxInfo.instrumentType, taxInfo.eurAmount);
                taxInfo.taxAmount = taxCalculation.taxAmount;
                taxInfo.taxRate = taxCalculation.taxRate;
                taxInfo.isExempt = taxCalculation.isExempt;
                taxInfo.exemptReason = taxCalculation.exemptReason;
                
                if (taxCalculation.warnings) {
                    warnings.push(...taxCalculation.warnings);
                }
            }
            
            // 5. Broker and exchange validation
            const brokerValidation = this.validateBrokerAndExchange(transaction.broker, transaction.exchange);
            if (!brokerValidation.isValid) {
                errors.push(...brokerValidation.errors);
            }
            if (brokerValidation.warnings) {
                warnings.push(...brokerValidation.warnings);
            }
            
            // 6. Fees validation
            const feeValidation = this.validateFees(transaction.fees, taxInfo.eurAmount);
            if (!feeValidation.isValid) {
                errors.push(...feeValidation.errors);
            }
            if (feeValidation.warnings) {
                warnings.push(...feeValidation.warnings);
            }
            
        } catch (error) {
            errors.push(`Validation error: ${error.message}`);
        }
        
        return {
            isValid: errors.length === 0,
            errors,
            warnings,
            taxInfo
        };
    }
    
    /**
     * Validate transaction and settlement dates
     */
    validateTransactionDate(transactionDate, settlementDate) {
        const errors = [];
        const warnings = [];
        
        // Validate transaction date format and value
        const transactionValidation = this.validateDateFormat(transactionDate);
        if (!transactionValidation.isValid) {
            errors.push(`Transaction date: ${transactionValidation.error}`);
            return { isValid: false, errors };
        }
        
        const txDate = transactionValidation.date;
        
        // Check if transaction date is not in the future
        const today = new Date();
        today.setHours(0, 0, 0, 0);
        
        if (txDate > today) {
            errors.push('Transaction date cannot be in the future');
        }
        
        // Check if transaction is too old (more than 7 years for tax purposes)
        const sevenYearsAgo = new Date();
        sevenYearsAgo.setFullYear(today.getFullYear() - 7);
        
        if (txDate < sevenYearsAgo) {
            warnings.push('Transaction is older than 7 years - may not be relevant for current tax obligations');
        }
        
        // Validate settlement date if provided
        if (settlementDate) {
            const settlementValidation = this.validateDateFormat(settlementDate);
            if (!settlementValidation.isValid) {
                errors.push(`Settlement date: ${settlementValidation.error}`);
            } else {
                const settDate = settlementValidation.date;
                
                // Settlement date should be after or equal to transaction date
                if (settDate < txDate) {
                    errors.push('Settlement date cannot be before transaction date');
                }
                
                // Check for unusual settlement periods
                const daysDiff = Math.floor((settDate - txDate) / (1000 * 60 * 60 * 24));
                if (daysDiff > 5) {
                    warnings.push(`Unusual settlement period: ${daysDiff} days (standard is T+2 or T+3)`);
                }
            }
        } else {
            // Warning if settlement date is missing for certain transaction types
            warnings.push('Settlement date not provided - may be required for accurate tax reporting');
        }
        
        return { isValid: errors.length === 0, errors, warnings };
    }
    
    /**
     * Validate date format and convert to Date object
     */
    validateDateFormat(dateString) {
        if (!dateString || typeof dateString !== 'string') {
            return { isValid: false, error: 'Date is required' };
        }
        
        dateString = dateString.trim();
        
        for (const format of this.supportedDateFormats) {
            const match = dateString.match(format);
            if (match) {
                let day, month, year;
                
                if (format.source.includes('(\\d{4})-')) {
                    // YYYY-MM-DD format
                    [, year, month, day] = match;
                } else {
                    // DD/MM/YYYY, DD-MM-YYYY, DD.MM.YYYY formats
                    [, day, month, year] = match;
                }
                
                day = parseInt(day, 10);
                month = parseInt(month, 10);
                year = parseInt(year, 10);
                
                // Validate date components
                if (month < 1 || month > 12) {
                    return { isValid: false, error: 'Invalid month' };
                }
                
                if (day < 1 || day > 31) {
                    return { isValid: false, error: 'Invalid day' };
                }
                
                if (year < 1900 || year > 2100) {
                    return { isValid: false, error: 'Invalid year' };
                }
                
                // Create date and validate it exists
                const date = new Date(year, month - 1, day);
                if (date.getFullYear() !== year || date.getMonth() !== month - 1 || date.getDate() !== day) {
                    return { isValid: false, error: 'Invalid date (e.g., February 30th)' };
                }
                
                return { isValid: true, date, format: format.source };
            }
        }
        
        return {
            isValid: false,
            error: 'Invalid date format. Use DD/MM/YYYY, YYYY-MM-DD, DD-MM-YYYY, or DD.MM.YYYY'
        };
    }
    
    /**
     * Enhanced ISIN validation with instrument type detection
     */
    validateISIN(isin, exchange) {
        const errors = [];
        const warnings = [];
        
        if (!isin || typeof isin !== 'string') {
            return { isValid: false, errors: ['ISIN is required'] };
        }
        
        isin = isin.trim().toUpperCase();
        
        // Basic format validation
        if (isin.length !== 12) {
            errors.push('ISIN must be exactly 12 characters');
        }
        
        if (!/^[A-Z]{2}[A-Z0-9]{10}$/.test(isin)) {
            errors.push('ISIN format invalid - must start with 2 letters followed by 10 alphanumeric characters');
        }
        
        if (errors.length > 0) {
            return { isValid: false, errors };
        }
        
        // Validate checksum
        const checksumValidation = this.validateISINChecksum(isin);
        if (!checksumValidation.isValid) {
            errors.push('ISIN checksum validation failed');
        }
        
        // Determine instrument type
        const instrumentType = this.determineInstrumentType(isin, exchange);
        
        // Country code validation
        const countryCode = isin.substring(0, 2);
        const countryValidation = this.validateISINCountryCode(countryCode);
        if (!countryValidation.isValid) {
            warnings.push(`Unknown country code: ${countryCode}`);
        }
        
        // Belgian-specific validations
        if (countryCode === 'BE') {
            // Additional validations for Belgian instruments if needed
        }
        
        return {
            isValid: errors.length === 0,
            errors,
            warnings,
            instrumentType,
            countryCode
        };
    }
    
    /**
     * Validate ISIN checksum using Luhn algorithm
     */
    validateISINChecksum(isin) {
        try {
            // Convert letters to numbers: A=10, B=11, ..., Z=35
            let digits = '';
            for (let i = 0; i < 11; i++) {
                const char = isin[i];
                if (/[A-Z]/.test(char)) {
                    digits += (char.charCodeAt(0) - 55).toString();
                } else {
                    digits += char;
                }
            }
            
            // Apply Luhn algorithm
            let sum = 0;
            let isEven = false;
            
            for (let i = digits.length - 1; i >= 0; i--) {
                let digit = parseInt(digits[i], 10);
                
                if (isEven) {
                    digit *= 2;
                    if (digit > 9) {
                        digit -= 9;
                    }
                }
                
                sum += digit;
                isEven = !isEven;
            }
            
            const checkDigit = (10 - (sum % 10)) % 10;
            const providedCheckDigit = parseInt(isin[11], 10);
            
            return {
                isValid: checkDigit === providedCheckDigit,
                expectedCheckDigit: checkDigit,
                providedCheckDigit
            };
            
        } catch (error) {
            return { isValid: false, error: error.message };
        }
    }
    
    /**
     * Determine instrument type from ISIN and exchange
     */
    determineInstrumentType(isin, exchange) {
        const exchangeUpper = (exchange || '').toUpperCase();
        
        // ETF detection patterns
        const etfPatterns = [
            /ETF/i,
            /TRACKER/i,
            /ISHARES/i,
            /VANGUARD/i,
            /SPDR/i
        ];
        
        if (etfPatterns.some(pattern => pattern.test(exchangeUpper)) || 
            etfPatterns.some(pattern => pattern.test(isin))) {
            return 'etfs';
        }
        
        // Bond detection (country codes and patterns)
        const bondCountries = ['XS', 'XF']; // International bonds
        if (bondCountries.includes(isin.substring(0, 2))) {
            return 'bonds';
        }
        
        // Warrant detection
        if (/WARRANT/i.test(exchangeUpper) || /WRT$/i.test(isin)) {
            return 'warrants';
        }
        
        // Structured product detection
        if (/STRUCTURED/i.test(exchangeUpper) || /CERT/i.test(exchangeUpper)) {
            return 'structured_products';
        }
        
        // Default to stocks
        return 'stocks';
    }
    
    /**
     * Validate ISIN country code
     */
    validateISINCountryCode(countryCode) {
        const validCountryCodes = [
            'AD', 'AE', 'AF', 'AG', 'AI', 'AL', 'AM', 'AO', 'AQ', 'AR', 'AS', 'AT',
            'AU', 'AW', 'AX', 'AZ', 'BA', 'BB', 'BD', 'BE', 'BF', 'BG', 'BH', 'BI',
            'BJ', 'BL', 'BM', 'BN', 'BO', 'BQ', 'BR', 'BS', 'BT', 'BV', 'BW', 'BY',
            'BZ', 'CA', 'CC', 'CD', 'CF', 'CG', 'CH', 'CI', 'CK', 'CL', 'CM', 'CN',
            'CO', 'CR', 'CU', 'CV', 'CW', 'CX', 'CY', 'CZ', 'DE', 'DJ', 'DK', 'DM',
            'DO', 'DZ', 'EC', 'EE', 'EG', 'EH', 'ER', 'ES', 'ET', 'FI', 'FJ', 'FK',
            'FM', 'FO', 'FR', 'GA', 'GB', 'GD', 'GE', 'GF', 'GG', 'GH', 'GI', 'GL',
            'GM', 'GN', 'GP', 'GQ', 'GR', 'GS', 'GT', 'GU', 'GW', 'GY', 'HK', 'HM',
            'HN', 'HR', 'HT', 'HU', 'ID', 'IE', 'IL', 'IM', 'IN', 'IO', 'IQ', 'IR',
            'IS', 'IT', 'JE', 'JM', 'JO', 'JP', 'KE', 'KG', 'KH', 'KI', 'KM', 'KN',
            'KP', 'KR', 'KW', 'KY', 'KZ', 'LA', 'LB', 'LC', 'LI', 'LK', 'LR', 'LS',
            'LT', 'LU', 'LV', 'LY', 'MA', 'MC', 'MD', 'ME', 'MF', 'MG', 'MH', 'MK',
            'ML', 'MM', 'MN', 'MO', 'MP', 'MQ', 'MR', 'MS', 'MT', 'MU', 'MV', 'MW',
            'MX', 'MY', 'MZ', 'NA', 'NC', 'NE', 'NF', 'NG', 'NI', 'NL', 'NO', 'NP',
            'NR', 'NU', 'NZ', 'OM', 'PA', 'PE', 'PF', 'PG', 'PH', 'PK', 'PL', 'PM',
            'PN', 'PR', 'PS', 'PT', 'PW', 'PY', 'QA', 'RE', 'RO', 'RS', 'RU', 'RW',
            'SA', 'SB', 'SC', 'SD', 'SE', 'SG', 'SH', 'SI', 'SJ', 'SK', 'SL', 'SM',
            'SN', 'SO', 'SR', 'SS', 'ST', 'SV', 'SX', 'SY', 'SZ', 'TC', 'TD', 'TF',
            'TG', 'TH', 'TJ', 'TK', 'TL', 'TM', 'TN', 'TO', 'TR', 'TT', 'TV', 'TW',
            'TZ', 'UA', 'UG', 'UM', 'US', 'UY', 'UZ', 'VA', 'VC', 'VE', 'VG', 'VI',
            'VN', 'VU', 'WF', 'WS', 'XF', 'XS', 'YE', 'YT', 'ZA', 'ZM', 'ZW'
        ];
        
        return { isValid: validCountryCodes.includes(countryCode) };
    }
    
    /**
     * Validate transaction amount and convert to EUR
     */
    validateAmount(quantity, price, currency) {
        const errors = [];
        
        // Validate quantity
        if (!quantity || isNaN(parseFloat(quantity))) {
            errors.push('Quantity must be a valid number');
        } else if (parseFloat(quantity) <= 0) {
            errors.push('Quantity must be greater than zero');
        }
        
        // Validate price
        if (!price || isNaN(parseFloat(price))) {
            errors.push('Price must be a valid number');
        } else if (parseFloat(price) <= 0) {
            errors.push('Price must be greater than zero');
        }
        
        // Validate currency
        if (!currency || typeof currency !== 'string') {
            errors.push('Currency is required');
        } else {
            const currencyUpper = currency.toUpperCase();
            if (!this.exchangeRates[currencyUpper]) {
                errors.push(`Unsupported currency: ${currency}`);
            }
        }
        
        if (errors.length > 0) {
            return { isValid: false, errors };
        }
        
        // Calculate amounts
        const quantityNum = parseFloat(quantity);
        const priceNum = parseFloat(price);
        const originalAmount = quantityNum * priceNum;
        
        // Convert to EUR
        const exchangeRate = this.exchangeRates[currency.toUpperCase()];
        const eurAmount = originalAmount * exchangeRate;
        
        return {
            isValid: true,
            originalAmount,
            eurAmount,
            exchangeRate,
            currency: currency.toUpperCase()
        };
    }
    
    /**
     * Calculate Belgian tax with all rules applied
     */
    calculateBelgianTax(transaction, instrumentType, eurAmount) {
        const warnings = [];
        
        // Check if transaction type is tax-exempt
        const transactionType = (transaction.transaction_type || '').toUpperCase();
        if (this.taxExemptTypes.includes(transactionType)) {
            return {
                taxAmount: 0,
                taxRate: 0,
                isExempt: true,
                exemptReason: `${transactionType} transactions are exempt from Belgian stock transaction tax`
            };
        }
        
        // Only BUY and SELL transactions are subject to tax
        if (!['BUY', 'SELL'].includes(transactionType)) {
            return {
                taxAmount: 0,
                taxRate: 0,
                isExempt: true,
                exemptReason: 'Only BUY and SELL transactions are subject to Belgian stock transaction tax'
            };
        }
        
        // Check minimum amount threshold
        const minimumAmount = this.minimumAmounts[instrumentType] || 1000;
        if (eurAmount < minimumAmount) {
            return {
                taxAmount: 0,
                taxRate: 0,
                isExempt: true,
                exemptReason: `Transaction amount (€${eurAmount.toFixed(2)}) is below the minimum threshold (€${minimumAmount})`
            };
        }
        
        // Calculate tax
        const taxRate = this.taxRates[instrumentType] || this.taxRates.stocks;
        const taxCap = this.taxCaps[instrumentType] || this.taxCaps.stocks;
        
        let calculatedTax = eurAmount * taxRate;
        
        // Apply cap
        if (calculatedTax > taxCap) {
            calculatedTax = taxCap;
            warnings.push(`Tax amount capped at €${taxCap} for ${instrumentType}`);
        }
        
        // Round to 2 decimal places
        const taxAmount = Math.round(calculatedTax * 100) / 100;
        
        return {
            taxAmount,
            taxRate,
            isExempt: false,
            appliedCap: calculatedTax !== taxAmount,
            warnings
        };
    }
    
    /**
     * Validate broker and exchange information
     */
    validateBrokerAndExchange(broker, exchange) {
        const errors = [];
        const warnings = [];
        
        // Validate broker
        if (!broker || typeof broker !== 'string' || !broker.trim()) {
            errors.push('Broker name is required');
        } else if (broker.trim().length < 2) {
            errors.push('Broker name too short');
        }
        
        // Validate exchange
        if (!exchange || typeof exchange !== 'string' || !exchange.trim()) {
            errors.push('Exchange name is required');
        } else if (exchange.trim().length < 2) {
            errors.push('Exchange name too short');
        }
        
        // Check if it's a Belgian exchange
        const exchangeUpper = (exchange || '').toUpperCase();
        const isBelgianExchange = this.belgianExchanges.some(be => 
            exchangeUpper.includes(be) || be.includes(exchangeUpper)
        );
        
        if (isBelgianExchange) {
            warnings.push('Transaction on Belgian exchange - special reporting rules may apply');
        }
        
        return { isValid: errors.length === 0, errors, warnings };
    }
    
    /**
     * Validate transaction fees
     */
    validateFees(fees, eurAmount) {
        const warnings = [];
        
        if (fees !== null && fees !== undefined && fees !== '') {
            const feesNum = parseFloat(fees);
            
            if (isNaN(feesNum)) {
                return { isValid: false, errors: ['Fees must be a valid number'] };
            }
            
            if (feesNum < 0) {
                return { isValid: false, errors: ['Fees cannot be negative'] };
            }
            
            // Warning if fees seem unusually high
            const feePercentage = (feesNum / eurAmount) * 100;
            if (feePercentage > 5) {
                warnings.push(`High fees: ${feePercentage.toFixed(2)}% of transaction amount`);
            }
        }
        
        return { isValid: true, warnings };
    }
    
    /**
     * Convert date to Belgian format (DD/MM/YYYY)
     */
    formatDateBelgian(date) {
        if (!date) return '';
        
        if (typeof date === 'string') {
            const validation = this.validateDateFormat(date);
            if (!validation.isValid) return date; // Return original if invalid
            date = validation.date;
        }
        
        const day = date.getDate().toString().padStart(2, '0');
        const month = (date.getMonth() + 1).toString().padStart(2, '0');
        const year = date.getFullYear();
        
        return `${day}/${month}/${year}`;
    }
    
    /**
     * Convert currency amount to EUR
     */
    convertToEUR(amount, fromCurrency) {
        if (typeof fromCurrency !== 'string') {
            throw new Error('Currency must be a string');
        }
        
        const currency = fromCurrency.toUpperCase();
        const rate = this.exchangeRates[currency];
        
        if (!rate) {
            throw new Error(`Exchange rate not available for ${currency}`);
        }
        
        return amount * rate;
    }
    
    /**
     * Get tax summary for a transaction
     */
    getTaxSummary(transaction) {
        const validation = this.validateTransaction(transaction);
        
        const summary = {
            isValid: validation.isValid,
            errors: validation.errors,
            warnings: validation.warnings,
            taxCalculation: null
        };
        
        if (validation.isValid && validation.taxInfo) {
            summary.taxCalculation = {
                instrumentType: validation.taxInfo.instrumentType,
                eurAmount: validation.taxInfo.eurAmount,
                taxAmount: validation.taxInfo.taxAmount,
                taxRate: validation.taxInfo.taxRate,
                isExempt: validation.taxInfo.isExempt,
                exemptReason: validation.taxInfo.exemptReason
            };
        }
        
        return summary;
    }
    
    /**
     * Update exchange rates (in production, call external API)
     */
    async updateExchangeRates() {
        // In production, fetch from European Central Bank or other reliable source
        // For now, using static rates
        console.log('Exchange rates are static. In production, implement API call to update rates.');
        return this.exchangeRates;
    }
}

// Export for different module systems
if (typeof module !== 'undefined' && module.exports) {
    module.exports = { BelgianTaxValidator };
} else {
    // Make available globally for browser use
    window.BelgianTaxValidator = BelgianTaxValidator;
}

// Integration with existing form validation
if (typeof window !== 'undefined') {
    window.createBelgianTaxValidator = function() {
        return new BelgianTaxValidator();
    };
    
    // Enhance existing form validator if available
    if (window.BelgianTaxFormValidator) {
        const originalValidator = window.BelgianTaxFormValidator;
        
        // Extend the form validator with enhanced validation
        originalValidator.prototype.validateWithEnhancedRules = function(formData) {
            const taxValidator = new BelgianTaxValidator();
            return taxValidator.validateTransaction(formData);
        };
        
        // Add currency conversion helper
        originalValidator.prototype.convertToEUR = function(amount, currency) {
            const taxValidator = new BelgianTaxValidator();
            return taxValidator.convertToEUR(amount, currency);
        };
        
        // Add tax calculation helper
        originalValidator.prototype.calculateTax = function(formData) {
            const taxValidator = new BelgianTaxValidator();
            const validation = taxValidator.validateTransaction(formData);
            return validation.taxInfo;
        };
    }
}