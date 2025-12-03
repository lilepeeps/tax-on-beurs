/**
 * CSVImport.js - CSV Import Functionality for Transaction Data
 * 
 * Provides secure CSV file upload, validation, preview, and bulk import
 * capabilities with comprehensive error handling and Belgian tax compliance.
 */

/**
 * CSV Import Manager
 * Handles all CSV import operations including file parsing, validation, and bulk processing
 */
class CSVImportManager {
    constructor(container, apiClient, formValidator) {
        this.container = container;
        this.api = apiClient;
        this.validator = formValidator;
        this.csvData = [];
        this.validRows = [];
        this.invalidRows = [];
        this.importResults = null;
        this.isProcessing = false;
        
        // File upload constraints
        this.maxFileSize = 10 * 1024 * 1024; // 10MB
        this.allowedExtensions = ['.csv'];
        this.maxRows = 10000; // Maximum rows per import
        
        // Expected CSV columns (order flexible)
        this.requiredColumns = [
            'transaction_date',
            'transaction_type', 
            'isin',
            'quantity',
            'price',
            'currency',
            'exchange',
            'broker'
        ];
        
        this.optionalColumns = [
            'fees',
            'notes',
            'settlement_date'
        ];
        
        this.init();
    }
    
    /**
     * Initialize the CSV import manager
     */
    init() {
        this.createLayout();
        this.attachEventListeners();
    }
    
    /**
     * Create the UI layout
     */
    createLayout() {
        this.container.innerHTML = `
            <div class="csv-import-container">
                <!-- Header -->
                <div class="csv-import-header mb-6">
                    <div class="flex justify-between items-center">
                        <div>
                            <h2 class="text-2xl font-bold text-primary">Import Transactions from CSV</h2>
                            <p class="text-sm text-gray mt-1">Upload and validate transaction data in bulk</p>
                        </div>
                        <button type="button" class="btn btn-secondary" id="download-template-btn">
                            📄 Download Template
                        </button>
                    </div>
                </div>
                
                <!-- Import Steps -->
                <div class="import-steps mb-6">
                    <div class="flex items-center justify-center gap-4">
                        <div class="step active" id="step-upload">
                            <div class="step-number">1</div>
                            <div class="step-label">Upload File</div>
                        </div>
                        <div class="step-connector"></div>
                        <div class="step" id="step-validate">
                            <div class="step-number">2</div>
                            <div class="step-label">Validate Data</div>
                        </div>
                        <div class="step-connector"></div>
                        <div class="step" id="step-preview">
                            <div class="step-number">3</div>
                            <div class="step-label">Preview & Confirm</div>
                        </div>
                        <div class="step-connector"></div>
                        <div class="step" id="step-import">
                            <div class="step-number">4</div>
                            <div class="step-label">Import Results</div>
                        </div>
                    </div>
                </div>
                
                <!-- File Upload Section -->
                <div id="upload-section" class="bg-white rounded-lg shadow-sm border p-6 mb-6">
                    <div class="text-center">
                        <div class="mb-4">
                            <div class="w-16 h-16 mx-auto bg-light rounded-full flex items-center justify-center mb-3">
                                <span class="text-2xl">📊</span>
                            </div>
                            <h3 class="text-lg font-medium text-dark mb-2">Upload CSV File</h3>
                            <p class="text-sm text-gray">
                                Drag and drop your CSV file here, or click to browse
                            </p>
                        </div>
                        
                        <!-- File Drop Zone -->
                        <div id="file-drop-zone" class="border-2 border-dashed border-light rounded-lg p-8 transition-colors hover:border-primary hover:bg-blue-50">
                            <input type="file" id="file-input" class="hidden" accept=".csv" />
                            <div class="text-center">
                                <div class="text-4xl mb-4">📁</div>
                                <p class="text-lg font-medium text-dark mb-1">Drop CSV file here</p>
                                <p class="text-sm text-gray mb-4">or <span class="text-primary cursor-pointer" id="browse-files">browse files</span></p>
                                <p class="text-xs text-gray">Maximum file size: 10MB</p>
                            </div>
                        </div>
                        
                        <!-- File Info -->
                        <div id="file-info" class="mt-4 hidden">
                            <div class="bg-light rounded-lg p-4">
                                <div class="flex items-center justify-between">
                                    <div class="flex items-center gap-3">
                                        <span class="text-2xl">📄</span>
                                        <div class="text-left">
                                            <p class="font-medium text-dark" id="file-name"></p>
                                            <p class="text-sm text-gray" id="file-size"></p>
                                        </div>
                                    </div>
                                    <button type="button" class="text-error hover:text-red-700" id="remove-file-btn">
                                        🗑️
                                    </button>
                                </div>
                            </div>
                        </div>
                    </div>
                    
                    <!-- CSV Format Requirements -->
                    <div class="mt-6 pt-6 border-t">
                        <h4 class="font-medium text-dark mb-3">CSV Format Requirements</h4>
                        <div class="grid grid-cols-1 md:grid-cols-2 gap-4 text-sm">
                            <div>
                                <h5 class="font-medium text-dark mb-2">Required Columns:</h5>
                                <ul class="space-y-1 text-gray">
                                    <li>• transaction_date (DD/MM/YYYY or YYYY-MM-DD)</li>
                                    <li>• transaction_type (BUY, SELL, DIVIDEND, etc.)</li>
                                    <li>• isin (12-character code)</li>
                                    <li>• quantity (number)</li>
                                    <li>• price (number)</li>
                                    <li>• currency (EUR, USD, GBP, etc.)</li>
                                    <li>• exchange (stock exchange name)</li>
                                    <li>• broker (broker name)</li>
                                </ul>
                            </div>
                            <div>
                                <h5 class="font-medium text-dark mb-2">Optional Columns:</h5>
                                <ul class="space-y-1 text-gray">
                                    <li>• fees (transaction fees)</li>
                                    <li>• notes (additional information)</li>
                                    <li>• settlement_date (DD/MM/YYYY or YYYY-MM-DD)</li>
                                </ul>
                                <h5 class="font-medium text-dark mb-2 mt-4">Notes:</h5>
                                <ul class="space-y-1 text-gray">
                                    <li>• Column order is flexible</li>
                                    <li>• Headers must match exactly</li>
                                    <li>• Maximum 10,000 rows per file</li>
                                </ul>
                            </div>
                        </div>
                    </div>
                </div>
                
                <!-- Processing Section -->
                <div id="processing-section" class="hidden">
                    <!-- Validation Results -->
                    <div id="validation-results" class="bg-white rounded-lg shadow-sm border mb-6">
                        <div class="p-6">
                            <div class="flex justify-between items-center mb-4">
                                <h3 class="text-lg font-medium text-dark">Validation Results</h3>
                                <div class="flex gap-2">
                                    <button type="button" class="btn btn-secondary text-sm" id="download-errors-btn">
                                        📊 Download Error Report
                                    </button>
                                    <button type="button" class="btn btn-secondary text-sm" id="back-to-upload-btn">
                                        ⬅️ Back to Upload
                                    </button>
                                </div>
                            </div>
                            
                            <!-- Summary Cards -->
                            <div class="grid grid-cols-1 md:grid-cols-4 gap-4 mb-6">
                                <div class="bg-light rounded-lg p-4 text-center">
                                    <div class="text-2xl font-bold text-dark" id="total-rows">0</div>
                                    <div class="text-sm text-gray">Total Rows</div>
                                </div>
                                <div class="bg-success-light rounded-lg p-4 text-center">
                                    <div class="text-2xl font-bold text-success" id="valid-rows">0</div>
                                    <div class="text-sm text-gray">Valid Rows</div>
                                </div>
                                <div class="bg-error-light rounded-lg p-4 text-center">
                                    <div class="text-2xl font-bold text-error" id="invalid-rows">0</div>
                                    <div class="text-sm text-gray">Invalid Rows</div>
                                </div>
                                <div class="bg-warning-light rounded-lg p-4 text-center">
                                    <div class="text-2xl font-bold text-warning-orange" id="error-count">0</div>
                                    <div class="text-sm text-gray">Total Errors</div>
                                </div>
                            </div>
                            
                            <!-- Error Summary -->
                            <div id="error-summary" class="mb-4 hidden">
                                <h4 class="font-medium text-dark mb-3">Common Errors</h4>
                                <div id="error-list" class="space-y-2">
                                    <!-- Error items will be inserted here -->
                                </div>
                            </div>
                        </div>
                    </div>
                    
                    <!-- Data Preview -->
                    <div id="preview-section" class="bg-white rounded-lg shadow-sm border mb-6">
                        <div class="p-6">
                            <div class="flex justify-between items-center mb-4">
                                <h3 class="text-lg font-medium text-dark">Data Preview</h3>
                                <div class="flex gap-2">
                                    <select id="preview-filter" class="form-select text-sm">
                                        <option value="all">All Rows</option>
                                        <option value="valid">Valid Rows Only</option>
                                        <option value="invalid">Invalid Rows Only</option>
                                    </select>
                                </div>
                            </div>
                            
                            <div class="overflow-x-auto">
                                <table class="w-full text-sm" id="preview-table">
                                    <thead class="bg-light">
                                        <!-- Headers will be inserted here -->
                                    </thead>
                                    <tbody id="preview-tbody">
                                        <!-- Rows will be inserted here -->
                                    </tbody>
                                </table>
                            </div>
                            
                            <!-- Pagination for preview -->
                            <div class="flex justify-between items-center mt-4">
                                <div class="text-sm text-gray">
                                    Showing <span id="preview-from">1</span> to <span id="preview-to">10</span> 
                                    of <span id="preview-total">0</span> rows
                                </div>
                                <div class="flex gap-2">
                                    <button type="button" class="btn btn-secondary text-sm" id="preview-prev-btn" disabled>
                                        Previous
                                    </button>
                                    <button type="button" class="btn btn-secondary text-sm" id="preview-next-btn" disabled>
                                        Next
                                    </button>
                                </div>
                            </div>
                        </div>
                    </div>
                    
                    <!-- Import Actions -->
                    <div id="import-actions" class="bg-white rounded-lg shadow-sm border p-6">
                        <div class="flex justify-between items-center">
                            <div>
                                <h3 class="text-lg font-medium text-dark mb-2">Ready to Import</h3>
                                <p class="text-sm text-gray">
                                    <span id="import-count">0</span> valid transactions will be imported
                                </p>
                            </div>
                            <div class="flex gap-3">
                                <button type="button" class="btn btn-secondary" id="cancel-import-btn">
                                    Cancel
                                </button>
                                <button type="button" class="btn btn-primary" id="start-import-btn" disabled>
                                    🚀 Import Transactions
                                </button>
                            </div>
                        </div>
                        
                        <!-- Import Options -->
                        <div class="mt-4 pt-4 border-t">
                            <div class="flex items-center gap-4">
                                <label class="flex items-center gap-2">
                                    <input type="checkbox" id="skip-duplicates" class="form-checkbox" checked>
                                    <span class="text-sm">Skip duplicate transactions (based on date + ISIN + quantity)</span>
                                </label>
                                <label class="flex items-center gap-2">
                                    <input type="checkbox" id="validate-isin" class="form-checkbox" checked>
                                    <span class="text-sm">Validate ISIN checksums</span>
                                </label>
                            </div>
                        </div>
                    </div>
                </div>
                
                <!-- Import Progress Section -->
                <div id="import-progress-section" class="hidden">
                    <div class="bg-white rounded-lg shadow-sm border p-6">
                        <div class="text-center">
                            <h3 class="text-lg font-medium text-dark mb-4">Importing Transactions</h3>
                            
                            <!-- Progress Bar -->
                            <div class="w-full bg-light rounded-full h-3 mb-4">
                                <div id="import-progress-bar" class="bg-primary h-3 rounded-full transition-all duration-300" style="width: 0%"></div>
                            </div>
                            
                            <!-- Progress Info -->
                            <div class="flex justify-between text-sm text-gray mb-4">
                                <span>Progress: <span id="import-progress-text">0%</span></span>
                                <span><span id="imported-count">0</span> / <span id="total-import-count">0</span> transactions</span>
                            </div>
                            
                            <!-- Current Action -->
                            <p class="text-sm text-dark" id="current-action">Starting import...</p>
                            
                            <!-- Cancel Button -->
                            <button type="button" class="btn btn-secondary mt-4" id="cancel-import-progress-btn">
                                Stop Import
                            </button>
                        </div>
                    </div>
                </div>
                
                <!-- Import Results Section -->
                <div id="import-results-section" class="hidden">
                    <div class="bg-white rounded-lg shadow-sm border p-6">
                        <div class="text-center mb-6">
                            <div id="import-success-icon" class="text-6xl mb-4 hidden">✅</div>
                            <div id="import-partial-icon" class="text-6xl mb-4 hidden">⚠️</div>
                            <div id="import-error-icon" class="text-6xl mb-4 hidden">❌</div>
                            
                            <h3 class="text-lg font-medium text-dark mb-2" id="import-results-title">Import Complete</h3>
                            <p class="text-sm text-gray" id="import-results-summary"></p>
                        </div>
                        
                        <!-- Results Summary -->
                        <div class="grid grid-cols-1 md:grid-cols-3 gap-4 mb-6">
                            <div class="bg-success-light rounded-lg p-4 text-center">
                                <div class="text-2xl font-bold text-success" id="successful-imports">0</div>
                                <div class="text-sm text-gray">Successful</div>
                            </div>
                            <div class="bg-error-light rounded-lg p-4 text-center">
                                <div class="text-2xl font-bold text-error" id="failed-imports">0</div>
                                <div class="text-sm text-gray">Failed</div>
                            </div>
                            <div class="bg-warning-light rounded-lg p-4 text-center">
                                <div class="text-2xl font-bold text-warning-orange" id="skipped-imports">0</div>
                                <div class="text-sm text-gray">Skipped</div>
                            </div>
                        </div>
                        
                        <!-- Failed Transactions -->
                        <div id="failed-transactions" class="mb-6 hidden">
                            <h4 class="font-medium text-dark mb-3">Failed Transactions</h4>
                            <div class="bg-error-light rounded-lg p-4">
                                <div class="overflow-x-auto">
                                    <table class="w-full text-sm">
                                        <thead>
                                            <tr class="border-b">
                                                <th class="text-left py-2">Row</th>
                                                <th class="text-left py-2">ISIN</th>
                                                <th class="text-left py-2">Date</th>
                                                <th class="text-left py-2">Error</th>
                                            </tr>
                                        </thead>
                                        <tbody id="failed-transactions-tbody">
                                            <!-- Failed transaction rows will be inserted here -->
                                        </tbody>
                                    </table>
                                </div>
                            </div>
                        </div>
                        
                        <!-- Actions -->
                        <div class="flex justify-center gap-3">
                            <button type="button" class="btn btn-secondary" id="download-results-btn">
                                📊 Download Results
                            </button>
                            <button type="button" class="btn btn-secondary" id="import-another-btn">
                                📥 Import Another File
                            </button>
                            <button type="button" class="btn btn-primary" id="view-transactions-btn">
                                📋 View All Transactions
                            </button>
                        </div>
                    </div>
                </div>
                
                <!-- Loading Overlay -->
                <div id="loading-overlay" class="fixed inset-0 bg-black bg-opacity-50 z-50 hidden">
                    <div class="flex items-center justify-center min-h-screen">
                        <div class="bg-white rounded-lg p-6 text-center">
                            <div class="spinner animate-spin mx-auto mb-4"></div>
                            <p class="text-sm text-dark" id="loading-message">Processing...</p>
                        </div>
                    </div>
                </div>
            </div>
        `;
    }
    
    /**
     * Attach event listeners
     */
    attachEventListeners() {
        const container = this.container;
        
        // File upload events
        const fileInput = container.querySelector('#file-input');
        const dropZone = container.querySelector('#file-drop-zone');
        const browseFiles = container.querySelector('#browse-files');
        
        browseFiles.addEventListener('click', () => fileInput.click());
        fileInput.addEventListener('change', (e) => this.handleFileSelect(e.target.files[0]));
        
        // Drag and drop
        dropZone.addEventListener('dragover', (e) => this.handleDragOver(e));
        dropZone.addEventListener('dragleave', (e) => this.handleDragLeave(e));
        dropZone.addEventListener('drop', (e) => this.handleDrop(e));
        
        // File management
        container.querySelector('#remove-file-btn').addEventListener('click', () => this.removeFile());
        container.querySelector('#download-template-btn').addEventListener('click', () => this.downloadTemplate());
        
        // Navigation
        container.querySelector('#back-to-upload-btn').addEventListener('click', () => this.showUploadSection());
        container.querySelector('#cancel-import-btn').addEventListener('click', () => this.showUploadSection());
        container.querySelector('#cancel-import-progress-btn').addEventListener('click', () => this.cancelImport());
        
        // Preview controls
        container.querySelector('#preview-filter').addEventListener('change', () => this.updatePreview());
        container.querySelector('#preview-prev-btn').addEventListener('click', () => this.previousPreviewPage());
        container.querySelector('#preview-next-btn').addEventListener('click', () => this.nextPreviewPage());
        
        // Import actions
        container.querySelector('#start-import-btn').addEventListener('click', () => this.startImport());
        container.querySelector('#download-errors-btn').addEventListener('click', () => this.downloadErrors());
        
        // Results actions
        container.querySelector('#download-results-btn').addEventListener('click', () => this.downloadResults());
        container.querySelector('#import-another-btn').addEventListener('click', () => this.startNewImport());
        container.querySelector('#view-transactions-btn').addEventListener('click', () => this.viewTransactions());
    }
    
    /**
     * Handle drag over event
     */
    handleDragOver(e) {
        e.preventDefault();
        e.dataTransfer.dropEffect = 'copy';
        e.currentTarget.classList.add('border-primary', 'bg-blue-50');
    }
    
    /**
     * Handle drag leave event
     */
    handleDragLeave(e) {
        e.currentTarget.classList.remove('border-primary', 'bg-blue-50');
    }
    
    /**
     * Handle drop event
     */
    handleDrop(e) {
        e.preventDefault();
        e.currentTarget.classList.remove('border-primary', 'bg-blue-50');
        
        const files = e.dataTransfer.files;
        if (files.length > 0) {
            this.handleFileSelect(files[0]);
        }
    }
    
    /**
     * Handle file selection
     */
    async handleFileSelect(file) {
        if (!this.validateFile(file)) {
            return;
        }
        
        this.showFileInfo(file);
        await this.processFile(file);
    }
    
    /**
     * Validate selected file
     */
    validateFile(file) {
        if (!file) {
            return false;
        }
        
        // Check file extension
        const extension = '.' + file.name.split('.').pop().toLowerCase();
        if (!this.allowedExtensions.includes(extension)) {
            this.showError(`Invalid file type. Please upload a CSV file.`);
            return false;
        }
        
        // Check file size
        if (file.size > this.maxFileSize) {
            this.showError(`File too large. Maximum size is ${this.maxFileSize / (1024 * 1024)}MB.`);
            return false;
        }
        
        // Check if file is empty
        if (file.size === 0) {
            this.showError('File is empty. Please select a valid CSV file.');
            return false;
        }
        
        return true;
    }
    
    /**
     * Show file info
     */
    showFileInfo(file) {
        const fileInfo = this.container.querySelector('#file-info');
        const fileName = this.container.querySelector('#file-name');
        const fileSize = this.container.querySelector('#file-size');
        
        fileName.textContent = file.name;
        fileSize.textContent = this.formatFileSize(file.size);
        fileInfo.classList.remove('hidden');
    }
    
    /**
     * Format file size for display
     */
    formatFileSize(bytes) {
        if (bytes === 0) return '0 Bytes';
        const k = 1024;
        const sizes = ['Bytes', 'KB', 'MB', 'GB'];
        const i = Math.floor(Math.log(bytes) / Math.log(k));
        return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
    }
    
    /**
     * Remove selected file
     */
    removeFile() {
        this.container.querySelector('#file-info').classList.add('hidden');
        this.container.querySelector('#file-input').value = '';
        this.csvData = [];
        this.validRows = [];
        this.invalidRows = [];
        this.showUploadSection();
    }
    
    /**
     * Process CSV file
     */
    async processFile(file) {
        try {
            this.showLoading('Reading CSV file...');
            
            const text = await this.readFileAsText(file);
            const parsedData = this.parseCSV(text);
            
            if (parsedData.length === 0) {
                throw new Error('No data found in CSV file');
            }
            
            if (parsedData.length > this.maxRows) {
                throw new Error(`Too many rows. Maximum allowed: ${this.maxRows}`);
            }
            
            this.csvData = parsedData;
            this.validateData();
            this.showProcessingSection();
            this.updateStep('validate');
            
        } catch (error) {
            console.error('Error processing file:', error);
            this.showError(error.message);
        } finally {
            this.hideLoading();
        }
    }
    
    /**
     * Read file as text
     */
    readFileAsText(file) {
        return new Promise((resolve, reject) => {
            const reader = new FileReader();
            reader.onload = (e) => resolve(e.target.result);
            reader.onerror = () => reject(new Error('Failed to read file'));
            reader.readAsText(file);
        });
    }
    
    /**
     * Parse CSV content
     */
    parseCSV(text) {
        const lines = text.split('\n').map(line => line.trim()).filter(line => line);
        
        if (lines.length === 0) {
            throw new Error('CSV file is empty');
        }
        
        const headers = this.parseCSVLine(lines[0]);
        const data = [];
        
        for (let i = 1; i < lines.length; i++) {
            const values = this.parseCSVLine(lines[i]);
            if (values.length > 0) {
                const row = { _rowNumber: i + 1 };
                headers.forEach((header, index) => {
                    row[header] = values[index] || '';
                });
                data.push(row);
            }
        }
        
        return data;
    }
    
    /**
     * Parse single CSV line (handles quotes and commas)
     */
    parseCSVLine(line) {
        const result = [];
        let current = '';
        let inQuotes = false;
        
        for (let i = 0; i < line.length; i++) {
            const char = line[i];
            
            if (char === '"') {
                if (inQuotes && line[i + 1] === '"') {
                    // Escaped quote
                    current += '"';
                    i++; // Skip next quote
                } else {
                    // Toggle quote state
                    inQuotes = !inQuotes;
                }
            } else if (char === ',' && !inQuotes) {
                result.push(current.trim());
                current = '';
            } else {
                current += char;
            }
        }
        
        result.push(current.trim());
        return result;
    }
    
    /**
     * Validate CSV data
     */
    validateData() {
        this.validRows = [];
        this.invalidRows = [];
        
        // Check for required columns
        const firstRow = this.csvData[0];
        const missingColumns = this.requiredColumns.filter(col => !(col in firstRow));
        
        if (missingColumns.length > 0) {
            throw new Error(`Missing required columns: ${missingColumns.join(', ')}`);
        }
        
        // Validate each row
        this.csvData.forEach((row, index) => {
            const errors = this.validateRow(row);
            
            if (errors.length === 0) {
                this.validRows.push(row);
            } else {
                this.invalidRows.push({
                    ...row,
                    _errors: errors
                });
            }
        });
        
        this.updateValidationResults();
    }
    
    /**
     * Validate individual row
     */
    validateRow(row) {
        const errors = [];
        
        // Validate transaction_date
        if (!row.transaction_date || !this.isValidDate(row.transaction_date)) {
            errors.push('Invalid transaction date format');
        }
        
        // Validate transaction_type
        const validTypes = ['BUY', 'SELL', 'DIVIDEND', 'SPLIT', 'MERGER', 'SPIN_OFF'];
        if (!validTypes.includes(row.transaction_type?.toUpperCase())) {
            errors.push('Invalid transaction type');
        }
        
        // Validate ISIN
        if (!row.isin || !this.isValidISIN(row.isin)) {
            errors.push('Invalid ISIN format');
        }
        
        // Validate quantity
        if (!row.quantity || isNaN(parseFloat(row.quantity)) || parseFloat(row.quantity) <= 0) {
            errors.push('Invalid quantity');
        }
        
        // Validate price
        if (!row.price || isNaN(parseFloat(row.price)) || parseFloat(row.price) <= 0) {
            errors.push('Invalid price');
        }
        
        // Validate currency
        const validCurrencies = ['EUR', 'USD', 'GBP', 'JPY', 'CHF', 'CAD'];
        if (!validCurrencies.includes(row.currency?.toUpperCase())) {
            errors.push('Invalid currency');
        }
        
        // Validate exchange
        if (!row.exchange?.trim()) {
            errors.push('Exchange is required');
        }
        
        // Validate broker
        if (!row.broker?.trim()) {
            errors.push('Broker is required');
        }
        
        return errors;
    }
    
    /**
     * Check if date is valid
     */
    isValidDate(dateString) {
        // Support DD/MM/YYYY and YYYY-MM-DD formats
        const ddmmyyyy = /^(\d{1,2})\/(\d{1,2})\/(\d{4})$/;
        const yyyymmdd = /^(\d{4})-(\d{1,2})-(\d{1,2})$/;
        
        if (ddmmyyyy.test(dateString)) {
            const [, day, month, year] = dateString.match(ddmmyyyy);
            const date = new Date(year, month - 1, day);
            return date.getFullYear() == year && date.getMonth() == month - 1 && date.getDate() == day;
        }
        
        if (yyyymmdd.test(dateString)) {
            const [, year, month, day] = dateString.match(yyyymmdd);
            const date = new Date(year, month - 1, day);
            return date.getFullYear() == year && date.getMonth() == month - 1 && date.getDate() == day;
        }
        
        return false;
    }
    
    /**
     * Validate ISIN format and checksum
     */
    isValidISIN(isin) {
        if (!isin || isin.length !== 12) {
            return false;
        }
        
        // Basic format check (2 letters + 10 alphanumeric)
        if (!/^[A-Z]{2}[A-Z0-9]{10}$/.test(isin)) {
            return false;
        }
        
        // Optional: Validate checksum using Luhn algorithm
        if (this.container.querySelector('#validate-isin')?.checked) {
            return this.validateISINChecksum(isin);
        }
        
        return true;
    }
    
    /**
     * Validate ISIN checksum using Luhn algorithm
     */
    validateISINChecksum(isin) {
        // Convert to numbers: A=10, B=11, ..., Z=35
        let digits = '';
        for (let i = 0; i < 11; i++) { // Exclude check digit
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
            let digit = parseInt(digits[i]);
            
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
        return checkDigit === parseInt(isin[11]);
    }
    
    /**
     * Update validation results display
     */
    updateValidationResults() {
        const totalRows = this.csvData.length;
        const validCount = this.validRows.length;
        const invalidCount = this.invalidRows.length;
        
        // Update summary cards
        this.container.querySelector('#total-rows').textContent = totalRows;
        this.container.querySelector('#valid-rows').textContent = validCount;
        this.container.querySelector('#invalid-rows').textContent = invalidCount;
        
        // Count total errors
        const totalErrors = this.invalidRows.reduce((sum, row) => sum + row._errors.length, 0);
        this.container.querySelector('#error-count').textContent = totalErrors;
        
        // Show/hide error summary
        const errorSummary = this.container.querySelector('#error-summary');
        if (invalidCount > 0) {
            this.updateErrorSummary();
            errorSummary.classList.remove('hidden');
        } else {
            errorSummary.classList.add('hidden');
        }
        
        // Update import count and enable/disable import button
        this.container.querySelector('#import-count').textContent = validCount;
        this.container.querySelector('#start-import-btn').disabled = validCount === 0;
        
        // Update preview
        this.updatePreview();
        this.updateStep('preview');
    }
    
    /**
     * Update error summary
     */
    updateErrorSummary() {
        const errorCounts = {};
        
        this.invalidRows.forEach(row => {
            row._errors.forEach(error => {
                errorCounts[error] = (errorCounts[error] || 0) + 1;
            });
        });
        
        const errorList = this.container.querySelector('#error-list');
        errorList.innerHTML = Object.entries(errorCounts)
            .sort(([,a], [,b]) => b - a)
            .slice(0, 5) // Show top 5 errors
            .map(([error, count]) => `
                <div class="flex justify-between items-center bg-error-light rounded p-2">
                    <span class="text-sm text-dark">${error}</span>
                    <span class="text-sm font-medium text-error">${count} rows</span>
                </div>
            `).join('');
    }
    
    /**
     * Update data preview
     */
    updatePreview() {
        const filter = this.container.querySelector('#preview-filter').value;
        let dataToShow = [];
        
        switch (filter) {
            case 'valid':
                dataToShow = this.validRows;
                break;
            case 'invalid':
                dataToShow = this.invalidRows;
                break;
            default:
                dataToShow = this.csvData;
        }
        
        // Show first 10 rows for now (pagination could be added)
        this.renderPreviewTable(dataToShow.slice(0, 10));
        
        // Update pagination info
        this.container.querySelector('#preview-total').textContent = dataToShow.length;
        this.container.querySelector('#preview-from').textContent = dataToShow.length > 0 ? '1' : '0';
        this.container.querySelector('#preview-to').textContent = Math.min(10, dataToShow.length);
    }
    
    /**
     * Render preview table
     */
    renderPreviewTable(data) {
        const table = this.container.querySelector('#preview-table');
        const thead = table.querySelector('thead');
        const tbody = this.container.querySelector('#preview-tbody');
        
        if (data.length === 0) {
            thead.innerHTML = '';
            tbody.innerHTML = '<tr><td colspan="100%" class="text-center py-4 text-gray">No data to display</td></tr>';
            return;
        }
        
        // Create headers
        const headers = Object.keys(data[0]).filter(key => !key.startsWith('_'));
        thead.innerHTML = `
            <tr>
                <th class="px-3 py-2 text-left text-xs font-medium text-gray uppercase">Row</th>
                ${headers.map(header => `
                    <th class="px-3 py-2 text-left text-xs font-medium text-gray uppercase">${header}</th>
                `).join('')}
                <th class="px-3 py-2 text-left text-xs font-medium text-gray uppercase">Status</th>
            </tr>
        `;
        
        // Create rows
        tbody.innerHTML = data.map((row, index) => {
            const isValid = !row._errors || row._errors.length === 0;
            const statusClass = isValid ? 'text-success' : 'text-error';
            const statusText = isValid ? '✓ Valid' : `❌ ${row._errors?.length || 0} errors`;
            
            return `
                <tr class="hover:bg-gray-50">
                    <td class="px-3 py-2 text-sm text-dark">${row._rowNumber || index + 1}</td>
                    ${headers.map(header => `
                        <td class="px-3 py-2 text-sm text-dark" title="${row[header] || ''}">${
                            (row[header] || '').toString().length > 20 
                                ? (row[header] || '').toString().substring(0, 20) + '...'
                                : (row[header] || '')
                        }</td>
                    `).join('')}
                    <td class="px-3 py-2 text-sm ${statusClass}">${statusText}</td>
                </tr>
            `;
        }).join('');
    }
    
    /**
     * Start import process
     */
    async startImport() {
        if (this.validRows.length === 0) {
            this.showError('No valid transactions to import');
            return;
        }
        
        try {
            this.isProcessing = true;
            this.showImportProgressSection();
            this.updateStep('import');
            
            const skipDuplicates = this.container.querySelector('#skip-duplicates').checked;
            
            let successful = 0;
            let failed = 0;
            let skipped = 0;
            const failedTransactions = [];
            
            this.container.querySelector('#total-import-count').textContent = this.validRows.length;
            
            // Process transactions in batches to avoid overwhelming the server
            const batchSize = 10;
            for (let i = 0; i < this.validRows.length; i += batchSize) {
                const batch = this.validRows.slice(i, i + batchSize);
                
                for (const row of batch) {
                    try {
                        this.container.querySelector('#current-action').textContent = 
                            `Importing transaction: ${row.isin} (${row.transaction_date})`;
                        
                        // Convert row to transaction format
                        const transaction = this.convertRowToTransaction(row);
                        
                        // Check for duplicates if enabled
                        if (skipDuplicates && await this.isDuplicate(transaction)) {
                            skipped++;
                        } else {
                            await this.api.transactions.createTransaction(transaction);
                            successful++;
                        }
                        
                    } catch (error) {
                        console.error('Error importing transaction:', error);
                        failed++;
                        failedTransactions.push({
                            row: row._rowNumber,
                            isin: row.isin,
                            date: row.transaction_date,
                            error: error.message
                        });
                    }
                    
                    // Update progress
                    const completed = successful + failed + skipped;
                    const progress = (completed / this.validRows.length) * 100;
                    this.updateImportProgress(progress, completed);
                    
                    // Small delay to prevent overwhelming the UI
                    await new Promise(resolve => setTimeout(resolve, 50));
                    
                    // Check if import was cancelled
                    if (!this.isProcessing) {
                        break;
                    }
                }
                
                if (!this.isProcessing) {
                    break;
                }
            }
            
            // Show results
            this.importResults = {
                successful,
                failed,
                skipped,
                failedTransactions
            };
            
            this.showImportResultsSection();
            
        } catch (error) {
            console.error('Import error:', error);
            this.showError('Import failed: ' + error.message);
            this.showUploadSection();
        } finally {
            this.isProcessing = false;
        }
    }
    
    /**
     * Convert CSV row to transaction object
     */
    convertRowToTransaction(row) {
        // Convert date format if needed
        let transactionDate = row.transaction_date;
        if (/^\d{1,2}\/\d{1,2}\/\d{4}$/.test(transactionDate)) {
            const [day, month, year] = transactionDate.split('/');
            transactionDate = `${year}-${month.padStart(2, '0')}-${day.padStart(2, '0')}`;
        }
        
        return {
            transaction_date: transactionDate,
            transaction_type: row.transaction_type.toUpperCase(),
            isin: row.isin.toUpperCase(),
            quantity: parseFloat(row.quantity),
            price: parseFloat(row.price),
            currency: row.currency.toUpperCase(),
            exchange: row.exchange,
            broker: row.broker,
            fees: row.fees ? parseFloat(row.fees) : 0,
            notes: row.notes || '',
            settlement_date: row.settlement_date || null
        };
    }
    
    /**
     * Check if transaction is duplicate
     */
    async isDuplicate(transaction) {
        try {
            const existingTransactions = await this.api.transactions.getTransactions({
                transaction_date: transaction.transaction_date,
                isin: transaction.isin,
                quantity: transaction.quantity
            });
            
            return existingTransactions.transactions && existingTransactions.transactions.length > 0;
        } catch (error) {
            // If we can't check for duplicates, assume not duplicate
            return false;
        }
    }
    
    /**
     * Update import progress
     */
    updateImportProgress(percentage, completed) {
        this.container.querySelector('#import-progress-bar').style.width = `${percentage}%`;
        this.container.querySelector('#import-progress-text').textContent = `${Math.round(percentage)}%`;
        this.container.querySelector('#imported-count').textContent = completed;
    }
    
    /**
     * Cancel import
     */
    cancelImport() {
        this.isProcessing = false;
        this.showUploadSection();
    }
    
    /**
     * Show import results
     */
    showImportResultsSection() {
        this.hideAllSections();
        this.container.querySelector('#import-results-section').classList.remove('hidden');
        
        const { successful, failed, skipped, failedTransactions } = this.importResults;
        
        // Update summary
        this.container.querySelector('#successful-imports').textContent = successful;
        this.container.querySelector('#failed-imports').textContent = failed;
        this.container.querySelector('#skipped-imports').textContent = skipped;
        
        // Determine overall result
        let icon, title, summary;
        if (failed === 0) {
            icon = 'import-success-icon';
            title = 'Import Successful!';
            summary = `Successfully imported ${successful} transactions${skipped > 0 ? ` (${skipped} duplicates skipped)` : ''}.`;
        } else if (successful > 0) {
            icon = 'import-partial-icon';
            title = 'Import Partially Complete';
            summary = `${successful} transactions imported successfully, ${failed} failed${skipped > 0 ? `, ${skipped} duplicates skipped` : ''}.`;
        } else {
            icon = 'import-error-icon';
            title = 'Import Failed';
            summary = `All transactions failed to import. Please check the error details below.`;
        }
        
        this.container.querySelector(`#${icon}`).classList.remove('hidden');
        this.container.querySelector('#import-results-title').textContent = title;
        this.container.querySelector('#import-results-summary').textContent = summary;
        
        // Show failed transactions if any
        if (failedTransactions.length > 0) {
            this.renderFailedTransactions(failedTransactions);
            this.container.querySelector('#failed-transactions').classList.remove('hidden');
        }
    }
    
    /**
     * Render failed transactions table
     */
    renderFailedTransactions(failedTransactions) {
        const tbody = this.container.querySelector('#failed-transactions-tbody');
        tbody.innerHTML = failedTransactions.map(transaction => `
            <tr class="border-b">
                <td class="py-2">${transaction.row}</td>
                <td class="py-2">${transaction.isin}</td>
                <td class="py-2">${transaction.date}</td>
                <td class="py-2 text-error">${transaction.error}</td>
            </tr>
        `).join('');
    }
    
    /**
     * Download CSV template
     */
    downloadTemplate() {
        const headers = [...this.requiredColumns, ...this.optionalColumns];
        const csvContent = headers.join(',') + '\n';
        
        // Add sample row
        const sampleRow = [
            '01/12/2024', // transaction_date
            'BUY', // transaction_type
            'US0378331005', // isin (Apple Inc.)
            '100', // quantity
            '150.25', // price
            'USD', // currency
            'NASDAQ', // exchange
            'Interactive Brokers', // broker
            '1.25', // fees
            'Sample transaction', // notes
            '03/12/2024' // settlement_date
        ];
        
        const fullContent = csvContent + sampleRow.join(',');
        this.downloadCSV(fullContent, 'transaction-template.csv');
    }
    
    /**
     * Download CSV file
     */
    downloadCSV(content, filename) {
        const blob = new Blob([content], { type: 'text/csv;charset=utf-8;' });
        const link = document.createElement('a');
        
        if (link.download !== undefined) {
            const url = URL.createObjectURL(blob);
            link.setAttribute('href', url);
            link.setAttribute('download', filename);
            link.style.visibility = 'hidden';
            document.body.appendChild(link);
            link.click();
            document.body.removeChild(link);
        }
    }
    
    /**
     * Download error report
     */
    downloadErrors() {
        if (this.invalidRows.length === 0) {
            return;
        }
        
        const headers = ['Row', 'ISIN', 'Date', 'Errors', 'Data'];
        let csvContent = headers.join(',') + '\n';
        
        this.invalidRows.forEach(row => {
            const errors = row._errors.join('; ');
            const data = JSON.stringify(row).replace(/"/g, '""');
            const rowData = [
                row._rowNumber,
                row.isin || '',
                row.transaction_date || '',
                `"${errors}"`,
                `"${data}"`
            ];
            csvContent += rowData.join(',') + '\n';
        });
        
        this.downloadCSV(csvContent, 'import-errors.csv');
    }
    
    /**
     * Download import results
     */
    downloadResults() {
        if (!this.importResults) {
            return;
        }
        
        const { successful, failed, skipped, failedTransactions } = this.importResults;
        
        const headers = ['Summary', 'Count'];
        let csvContent = headers.join(',') + '\n';
        
        csvContent += `Successful,${successful}\n`;
        csvContent += `Failed,${failed}\n`;
        csvContent += `Skipped,${skipped}\n\n`;
        
        if (failedTransactions.length > 0) {
            csvContent += 'Failed Transactions\n';
            csvContent += 'Row,ISIN,Date,Error\n';
            
            failedTransactions.forEach(transaction => {
                const rowData = [
                    transaction.row,
                    transaction.isin,
                    transaction.date,
                    `"${transaction.error}"`
                ];
                csvContent += rowData.join(',') + '\n';
            });
        }
        
        this.downloadCSV(csvContent, 'import-results.csv');
    }
    
    /**
     * Start new import
     */
    startNewImport() {
        this.csvData = [];
        this.validRows = [];
        this.invalidRows = [];
        this.importResults = null;
        this.removeFile();
        this.showUploadSection();
        this.updateStep('upload');
    }
    
    /**
     * View transactions (emit event for parent component)
     */
    viewTransactions() {
        // Emit custom event that parent can listen to
        this.container.dispatchEvent(new CustomEvent('viewTransactions'));
    }
    
    /**
     * Show upload section
     */
    showUploadSection() {
        this.hideAllSections();
        this.container.querySelector('#upload-section').classList.remove('hidden');
        this.updateStep('upload');
    }
    
    /**
     * Show processing section
     */
    showProcessingSection() {
        this.hideAllSections();
        this.container.querySelector('#processing-section').classList.remove('hidden');
    }
    
    /**
     * Show import progress section
     */
    showImportProgressSection() {
        this.hideAllSections();
        this.container.querySelector('#import-progress-section').classList.remove('hidden');
    }
    
    /**
     * Hide all sections
     */
    hideAllSections() {
        const sections = [
            '#upload-section',
            '#processing-section', 
            '#import-progress-section',
            '#import-results-section'
        ];
        
        sections.forEach(selector => {
            this.container.querySelector(selector).classList.add('hidden');
        });
    }
    
    /**
     * Update step indicator
     */
    updateStep(stepName) {
        const steps = ['upload', 'validate', 'preview', 'import'];
        const stepIndex = steps.indexOf(stepName);
        
        this.container.querySelectorAll('.step').forEach((step, index) => {
            if (index <= stepIndex) {
                step.classList.add('active');
            } else {
                step.classList.remove('active');
            }
        });
    }
    
    /**
     * Show loading overlay
     */
    showLoading(message = 'Processing...') {
        this.container.querySelector('#loading-message').textContent = message;
        this.container.querySelector('#loading-overlay').classList.remove('hidden');
    }
    
    /**
     * Hide loading overlay
     */
    hideLoading() {
        this.container.querySelector('#loading-overlay').classList.add('hidden');
    }
    
    /**
     * Show error message
     */
    showError(message) {
        alert(message); // In production, use a proper error notification system
    }
    
    /**
     * Previous preview page (placeholder for full pagination)
     */
    previousPreviewPage() {
        // Implement pagination logic here
    }
    
    /**
     * Next preview page (placeholder for full pagination)
     */
    nextPreviewPage() {
        // Implement pagination logic here
    }
}

// Export for different module systems
if (typeof module !== 'undefined' && module.exports) {
    module.exports = { CSVImportManager };
} else {
    // Make available globally for browser use
    window.CSVImportManager = CSVImportManager;
}

// Initialize CSV import when container and API client are available
if (typeof window !== 'undefined') {
    window.initializeCSVImport = function(containerId, apiClient, formValidator) {
        const container = document.getElementById(containerId);
        if (container && apiClient) {
            window.csvImport = new CSVImportManager(container, apiClient, formValidator);
            return window.csvImport;
        } else {
            console.error('Container or API client not found for CSV import initialization');
        }
    };
}