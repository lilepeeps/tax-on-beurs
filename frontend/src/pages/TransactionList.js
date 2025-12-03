/**
 * TransactionList.js - Transaction List Display and CRUD Operations
 * 
 * Provides a comprehensive interface for viewing, creating, editing, and deleting
 * stock transactions with Belgian tax calculations and compliance features.
 */

/**
 * Transaction List Manager
 * Handles all transaction list operations with pagination, filtering, and CRUD
 */
class TransactionListManager {
    constructor(container, apiClient) {
        this.container = container;
        this.api = apiClient;
        this.transactions = [];
        this.filteredTransactions = [];
        this.currentPage = 1;
        this.itemsPerPage = 10;
        this.totalItems = 0;
        this.filters = {};
        this.sortBy = 'transaction_date';
        this.sortOrder = 'desc';
        this.selectedTransactions = new Set();
        
        this.isLoading = false;
        this.loadingElement = null;
        this.errorElement = null;
        
        this.init();
    }
    
    /**
     * Initialize the transaction list manager
     */
    init() {
        this.createLayout();
        this.attachEventListeners();
        this.loadTransactions();
    }
    
    /**
     * Create the UI layout
     */
    createLayout() {
        this.container.innerHTML = `
            <div class="transaction-list-container">
                <!-- Header with title and actions -->
                <div class="transaction-list-header flex justify-between items-center mb-6">
                    <div>
                        <h2 class="text-2xl font-bold text-primary">Stock Transactions</h2>
                        <p class="text-sm text-gray mt-1">Manage your Belgian stock transaction data</p>
                    </div>
                    <div class="flex gap-3">
                        <button type="button" class="btn btn-secondary" id="export-btn">
                            📊 Export CSV
                        </button>
                        <button type="button" class="btn btn-secondary" id="import-btn">
                            📥 Import CSV
                        </button>
                        <button type="button" class="btn btn-primary" id="add-transaction-btn">
                            ➕ Add Transaction
                        </button>
                    </div>
                </div>
                
                <!-- Search and filters -->
                <div class="transaction-filters bg-white rounded-lg shadow-sm border p-4 mb-6">
                    <div class="grid grid-cols-1 md:grid-cols-3 lg:grid-cols-4 gap-4">
                        <div class="form-field">
                            <label class="font-medium mb-1 text-sm text-gray" for="search-input">Search</label>
                            <input 
                                type="text" 
                                id="search-input" 
                                class="form-input text-sm" 
                                placeholder="Search ISIN, broker, exchange..."
                            >
                        </div>
                        
                        <div class="form-field">
                            <label class="font-medium mb-1 text-sm text-gray" for="type-filter">Transaction Type</label>
                            <select id="type-filter" class="form-select text-sm">
                                <option value="">All Types</option>
                                <option value="BUY">Buy</option>
                                <option value="SELL">Sell</option>
                                <option value="DIVIDEND">Dividend</option>
                                <option value="SPLIT">Stock Split</option>
                                <option value="MERGER">Merger</option>
                                <option value="SPIN_OFF">Spin-off</option>
                            </select>
                        </div>
                        
                        <div class="form-field">
                            <label class="font-medium mb-1 text-sm text-gray" for="currency-filter">Currency</label>
                            <select id="currency-filter" class="form-select text-sm">
                                <option value="">All Currencies</option>
                                <option value="EUR">EUR</option>
                                <option value="USD">USD</option>
                                <option value="GBP">GBP</option>
                                <option value="JPY">JPY</option>
                                <option value="CHF">CHF</option>
                                <option value="CAD">CAD</option>
                            </select>
                        </div>
                        
                        <div class="form-field">
                            <label class="font-medium mb-1 text-sm text-gray" for="date-range">Date Range</label>
                            <select id="date-range" class="form-select text-sm">
                                <option value="">All Dates</option>
                                <option value="today">Today</option>
                                <option value="week">This Week</option>
                                <option value="month">This Month</option>
                                <option value="quarter">This Quarter</option>
                                <option value="year">This Year</option>
                                <option value="custom">Custom Range</option>
                            </select>
                        </div>
                    </div>
                    
                    <!-- Custom date range (initially hidden) -->
                    <div id="custom-date-range" class="grid grid-cols-2 gap-4 mt-4 hidden">
                        <div class="form-field">
                            <label class="font-medium mb-1 text-sm text-gray" for="date-from">From Date</label>
                            <input type="date" id="date-from" class="form-input text-sm">
                        </div>
                        <div class="form-field">
                            <label class="font-medium mb-1 text-sm text-gray" for="date-to">To Date</label>
                            <input type="date" id="date-to" class="form-input text-sm">
                        </div>
                    </div>
                    
                    <div class="flex justify-between items-center mt-4">
                        <button type="button" class="btn btn-secondary text-sm" id="clear-filters-btn">
                            🗑️ Clear Filters
                        </button>
                        <div class="text-sm text-gray">
                            <span id="results-count">0</span> transactions found
                        </div>
                    </div>
                </div>
                
                <!-- Bulk actions (shown when transactions are selected) -->
                <div id="bulk-actions" class="bg-info-light border border-info rounded-lg p-4 mb-4 hidden">
                    <div class="flex justify-between items-center">
                        <span class="text-sm font-medium">
                            <span id="selected-count">0</span> transactions selected
                        </span>
                        <div class="flex gap-2">
                            <button type="button" class="btn btn-secondary text-sm" id="bulk-export-btn">
                                📊 Export Selected
                            </button>
                            <button type="button" class="btn btn-secondary text-sm" id="bulk-delete-btn">
                                🗑️ Delete Selected
                            </button>
                        </div>
                    </div>
                </div>
                
                <!-- Loading indicator -->
                <div id="loading-indicator" class="text-center py-8 hidden">
                    <div class="spinner animate-spin mx-auto mb-2"></div>
                    <p class="text-sm text-gray">Loading transactions...</p>
                </div>
                
                <!-- Error display -->
                <div id="error-display" class="bg-error-light border border-error rounded-lg p-4 mb-4 hidden">
                    <div class="flex items-center gap-2">
                        <span class="text-error">⚠️</span>
                        <span class="text-sm font-medium text-error" id="error-message"></span>
                    </div>
                </div>
                
                <!-- Transaction table -->
                <div class="transaction-table-container bg-white rounded-lg shadow-sm border overflow-hidden">
                    <div class="overflow-x-auto">
                        <table class="w-full" id="transactions-table">
                            <thead class="bg-light">
                                <tr>
                                    <th class="px-4 py-3 text-left text-xs font-medium text-gray uppercase tracking-wider">
                                        <input type="checkbox" id="select-all-checkbox" class="form-checkbox">
                                    </th>
                                    <th class="px-4 py-3 text-left text-xs font-medium text-gray uppercase tracking-wider cursor-pointer" data-sort="transaction_date">
                                        Date <span class="sort-indicator">↕️</span>
                                    </th>
                                    <th class="px-4 py-3 text-left text-xs font-medium text-gray uppercase tracking-wider cursor-pointer" data-sort="transaction_type">
                                        Type <span class="sort-indicator">↕️</span>
                                    </th>
                                    <th class="px-4 py-3 text-left text-xs font-medium text-gray uppercase tracking-wider cursor-pointer" data-sort="isin">
                                        ISIN <span class="sort-indicator">↕️</span>
                                    </th>
                                    <th class="px-4 py-3 text-left text-xs font-medium text-gray uppercase tracking-wider cursor-pointer" data-sort="quantity">
                                        Quantity <span class="sort-indicator">↕️</span>
                                    </th>
                                    <th class="px-4 py-3 text-left text-xs font-medium text-gray uppercase tracking-wider cursor-pointer" data-sort="price">
                                        Price <span class="sort-indicator">↕️</span>
                                    </th>
                                    <th class="px-4 py-3 text-left text-xs font-medium text-gray uppercase tracking-wider">
                                        Total Amount
                                    </th>
                                    <th class="px-4 py-3 text-left text-xs font-medium text-gray uppercase tracking-wider">
                                        Belgian Tax
                                    </th>
                                    <th class="px-4 py-3 text-left text-xs font-medium text-gray uppercase tracking-wider cursor-pointer" data-sort="exchange">
                                        Exchange <span class="sort-indicator">↕️</span>
                                    </th>
                                    <th class="px-4 py-3 text-left text-xs font-medium text-gray uppercase tracking-wider">
                                        Actions
                                    </th>
                                </tr>
                            </thead>
                            <tbody id="transactions-tbody" class="bg-white divide-y divide-gray-200">
                                <!-- Transaction rows will be inserted here -->
                            </tbody>
                        </table>
                    </div>
                    
                    <!-- Empty state -->
                    <div id="empty-state" class="text-center py-12 hidden">
                        <div class="text-6xl mb-4">📈</div>
                        <h3 class="text-lg font-medium text-gray mb-2">No transactions found</h3>
                        <p class="text-sm text-gray mb-4">Start by adding your first stock transaction.</p>
                        <button type="button" class="btn btn-primary" id="add-first-transaction-btn">
                            Add Your First Transaction
                        </button>
                    </div>
                </div>
                
                <!-- Pagination -->
                <div class="transaction-pagination flex justify-between items-center mt-6" id="pagination-container">
                    <div class="text-sm text-gray">
                        Showing <span id="showing-from">1</span> to <span id="showing-to">10</span> of <span id="total-count">0</span> results
                    </div>
                    <div class="flex items-center gap-2">
                        <select id="items-per-page" class="form-select text-sm">
                            <option value="10">10 per page</option>
                            <option value="25">25 per page</option>
                            <option value="50">50 per page</option>
                            <option value="100">100 per page</option>
                        </select>
                        <div class="flex gap-1">
                            <button type="button" class="btn btn-secondary text-sm" id="prev-page-btn" disabled>
                                Previous
                            </button>
                            <div id="page-numbers" class="flex gap-1">
                                <!-- Page numbers will be inserted here -->
                            </div>
                            <button type="button" class="btn btn-secondary text-sm" id="next-page-btn" disabled>
                                Next
                            </button>
                        </div>
                    </div>
                </div>
            </div>
            
            <!-- Transaction Modal (for add/edit) -->
            <div id="transaction-modal" class="fixed inset-0 bg-black bg-opacity-50 z-50 hidden">
                <div class="flex items-center justify-center min-h-screen p-4">
                    <div class="bg-white rounded-lg shadow-xl max-w-4xl w-full max-h-screen overflow-y-auto">
                        <div class="sticky top-0 bg-white border-b px-6 py-4">
                            <div class="flex justify-between items-center">
                                <h3 class="text-lg font-medium text-primary" id="modal-title">Add Transaction</h3>
                                <button type="button" class="text-gray hover:text-dark" id="close-modal-btn">
                                    ❌
                                </button>
                            </div>
                        </div>
                        <div class="p-6">
                            <!-- Transaction form will be inserted here -->
                            <div id="transaction-form-container"></div>
                        </div>
                    </div>
                </div>
            </div>
        `;
        
        this.loadingElement = this.container.querySelector('#loading-indicator');
        this.errorElement = this.container.querySelector('#error-display');
    }
    
    /**
     * Attach event listeners
     */
    attachEventListeners() {
        const container = this.container;
        
        // Search and filter events
        container.querySelector('#search-input').addEventListener('input', 
            this.debounce(() => this.handleSearch(), 300));
        
        container.querySelector('#type-filter').addEventListener('change', () => this.handleFilterChange());
        container.querySelector('#currency-filter').addEventListener('change', () => this.handleFilterChange());
        container.querySelector('#date-range').addEventListener('change', () => this.handleDateRangeChange());
        container.querySelector('#date-from').addEventListener('change', () => this.handleFilterChange());
        container.querySelector('#date-to').addEventListener('change', () => this.handleFilterChange());
        
        // Clear filters
        container.querySelector('#clear-filters-btn').addEventListener('click', () => this.clearFilters());
        
        // Action buttons
        container.querySelector('#add-transaction-btn').addEventListener('click', () => this.showTransactionModal());
        container.querySelector('#add-first-transaction-btn').addEventListener('click', () => this.showTransactionModal());
        container.querySelector('#export-btn').addEventListener('click', () => this.exportTransactions());
        container.querySelector('#import-btn').addEventListener('click', () => this.showImportDialog());
        
        // Bulk actions
        container.querySelector('#select-all-checkbox').addEventListener('change', (e) => this.handleSelectAll(e.target.checked));
        container.querySelector('#bulk-export-btn').addEventListener('click', () => this.exportSelectedTransactions());
        container.querySelector('#bulk-delete-btn').addEventListener('click', () => this.deleteSelectedTransactions());
        
        // Pagination
        container.querySelector('#items-per-page').addEventListener('change', () => this.handleItemsPerPageChange());
        container.querySelector('#prev-page-btn').addEventListener('click', () => this.goToPage(this.currentPage - 1));
        container.querySelector('#next-page-btn').addEventListener('click', () => this.goToPage(this.currentPage + 1));
        
        // Table sorting
        container.querySelectorAll('[data-sort]').forEach(header => {
            header.addEventListener('click', () => this.handleSort(header.dataset.sort));
        });
        
        // Modal events
        container.querySelector('#close-modal-btn').addEventListener('click', () => this.hideTransactionModal());
        container.querySelector('#transaction-modal').addEventListener('click', (e) => {
            if (e.target === e.currentTarget) this.hideTransactionModal();
        });
    }
    
    /**
     * Load transactions from API
     */
    async loadTransactions() {
        try {
            this.showLoading();
            this.hideError();
            
            const params = {
                page: this.currentPage,
                limit: this.itemsPerPage,
                sort: `${this.sortBy}:${this.sortOrder}`,
                ...this.filters
            };
            
            const response = await this.api.transactions.getTransactions(params);
            
            this.transactions = response.transactions || [];
            this.totalItems = response.total || 0;
            
            this.renderTransactions();
            this.updatePagination();
            this.updateResultsCount();
            
        } catch (error) {
            console.error('Error loading transactions:', error);
            this.showError('Failed to load transactions. Please try again.');
            this.renderEmptyState();
        } finally {
            this.hideLoading();
        }
    }
    
    /**
     * Render transactions in the table
     */
    renderTransactions() {
        const tbody = this.container.querySelector('#transactions-tbody');
        const emptyState = this.container.querySelector('#empty-state');
        
        if (this.transactions.length === 0) {
            tbody.innerHTML = '';
            this.container.querySelector('.transaction-table-container').style.display = 'none';
            emptyState.classList.remove('hidden');
            return;
        }
        
        this.container.querySelector('.transaction-table-container').style.display = 'block';
        emptyState.classList.add('hidden');
        
        tbody.innerHTML = this.transactions.map(transaction => this.renderTransactionRow(transaction)).join('');
        
        // Attach row event listeners
        this.attachRowEventListeners();
    }
    
    /**
     * Render individual transaction row
     */
    renderTransactionRow(transaction) {
        const totalAmount = (parseFloat(transaction.quantity) * parseFloat(transaction.price)).toFixed(2);
        const belgianTax = this.calculateBelgianTax(transaction);
        
        return `
            <tr class="hover:bg-gray-50 transaction-row" data-id="${transaction.id}">
                <td class="px-4 py-3">
                    <input type="checkbox" class="form-checkbox transaction-checkbox" data-id="${transaction.id}">
                </td>
                <td class="px-4 py-3 text-sm text-dark">
                    ${this.formatDate(transaction.transaction_date)}
                </td>
                <td class="px-4 py-3">
                    <span class="inline-flex items-center px-2 py-1 rounded-full text-xs font-medium ${this.getTypeColorClass(transaction.transaction_type)}">
                        ${transaction.transaction_type}
                    </span>
                </td>
                <td class="px-4 py-3 text-sm font-mono text-dark">
                    ${transaction.isin}
                </td>
                <td class="px-4 py-3 text-sm text-dark">
                    ${parseFloat(transaction.quantity).toLocaleString()}
                </td>
                <td class="px-4 py-3 text-sm text-dark">
                    ${parseFloat(transaction.price).toFixed(4)} ${transaction.currency}
                </td>
                <td class="px-4 py-3 text-sm font-medium text-dark">
                    ${totalAmount} ${transaction.currency}
                </td>
                <td class="px-4 py-3 text-sm text-primary font-medium">
                    €${belgianTax.toFixed(2)}
                </td>
                <td class="px-4 py-3 text-sm text-dark">
                    ${transaction.exchange}
                </td>
                <td class="px-4 py-3">
                    <div class="flex gap-2">
                        <button type="button" class="text-primary hover:text-primary-dark text-sm" onclick="transactionList.editTransaction('${transaction.id}')">
                            ✏️ Edit
                        </button>
                        <button type="button" class="text-error hover:text-red-700 text-sm" onclick="transactionList.deleteTransaction('${transaction.id}')">
                            🗑️ Delete
                        </button>
                    </div>
                </td>
            </tr>
        `;
    }
    
    /**
     * Calculate Belgian tax for transaction
     */
    calculateBelgianTax(transaction) {
        const amount = parseFloat(transaction.quantity) * parseFloat(transaction.price);
        
        // Determine instrument type based on ISIN or exchange
        let rate = 0.0035; // Default stock rate (0.35%)
        let cap = 1600; // Default cap
        
        // ETF detection (simplified)
        if (transaction.isin?.includes('ETF') || transaction.exchange?.includes('ETF')) {
            rate = 0.0012; // 0.12%
            cap = 40;
        }
        
        const tax = Math.min(amount * rate, cap);
        
        // Convert to EUR if needed (simplified)
        if (transaction.currency !== 'EUR') {
            // In production, use real exchange rates
            const exchangeRates = { USD: 0.85, GBP: 1.15, JPY: 0.0065, CHF: 0.95 };
            const euroRate = exchangeRates[transaction.currency] || 1;
            return tax * euroRate;
        }
        
        return tax;
    }
    
    /**
     * Get CSS class for transaction type badge
     */
    getTypeColorClass(type) {
        const colors = {
            'BUY': 'bg-success-light text-success',
            'SELL': 'bg-error-light text-error',
            'DIVIDEND': 'bg-info-light text-info',
            'SPLIT': 'bg-warning-light text-warning-orange',
            'MERGER': 'bg-accent-blue text-primary',
            'SPIN_OFF': 'bg-light text-gray'
        };
        return colors[type] || 'bg-light text-gray';
    }
    
    /**
     * Format date for display
     */
    formatDate(dateString) {
        const date = new Date(dateString);
        return date.toLocaleDateString('en-GB', {
            day: '2-digit',
            month: '2-digit',
            year: 'numeric'
        });
    }
    
    /**
     * Show transaction modal for add/edit
     */
    async showTransactionModal(transactionId = null) {
        const modal = this.container.querySelector('#transaction-modal');
        const modalTitle = this.container.querySelector('#modal-title');
        const formContainer = this.container.querySelector('#transaction-form-container');
        
        modalTitle.textContent = transactionId ? 'Edit Transaction' : 'Add Transaction';
        
        // Create transaction form
        const form = document.createElement('form');
        form.innerHTML = `<div id="transaction-form-fields"></div>`;
        formContainer.innerHTML = '';
        formContainer.appendChild(form);
        
        // Initialize form manager
        if (typeof BelgianTaxFormManager !== 'undefined') {
            this.formManager = new BelgianTaxFormManager(form);
            this.formManager.renderFields(form.querySelector('#transaction-form-fields'));
            
            // Load existing transaction data if editing
            if (transactionId) {
                try {
                    const transaction = await this.api.transactions.getTransaction(transactionId);
                    this.formManager.setFormData(transaction);
                } catch (error) {
                    console.error('Error loading transaction for edit:', error);
                    this.showError('Failed to load transaction data.');
                    return;
                }
            }
            
            // Handle form submission
            form.addEventListener('formSubmit', async (e) => {
                await this.handleTransactionSave(e.detail.formData, transactionId);
            });
        }
        
        modal.classList.remove('hidden');
        document.body.style.overflow = 'hidden';
    }
    
    /**
     * Hide transaction modal
     */
    hideTransactionModal() {
        const modal = this.container.querySelector('#transaction-modal');
        modal.classList.add('hidden');
        document.body.style.overflow = '';
        
        // Clean up form manager
        if (this.formManager) {
            this.formManager = null;
        }
    }
    
    /**
     * Handle transaction save (create/update)
     */
    async handleTransactionSave(formData, transactionId = null) {
        try {
            this.showLoading();
            
            let result;
            if (transactionId) {
                result = await this.api.transactions.updateTransaction(transactionId, formData);
            } else {
                result = await this.api.transactions.createTransaction(formData);
            }
            
            this.hideTransactionModal();
            await this.loadTransactions();
            
            // Show success message
            this.showSuccessMessage(transactionId ? 'Transaction updated successfully!' : 'Transaction created successfully!');
            
        } catch (error) {
            console.error('Error saving transaction:', error);
            this.showError(error.message || 'Failed to save transaction. Please try again.');
        } finally {
            this.hideLoading();
        }
    }
    
    /**
     * Edit transaction
     */
    editTransaction(transactionId) {
        this.showTransactionModal(transactionId);
    }
    
    /**
     * Delete transaction
     */
    async deleteTransaction(transactionId) {
        if (!confirm('Are you sure you want to delete this transaction? This action cannot be undone.')) {
            return;
        }
        
        try {
            this.showLoading();
            await this.api.transactions.deleteTransaction(transactionId);
            await this.loadTransactions();
            this.showSuccessMessage('Transaction deleted successfully!');
        } catch (error) {
            console.error('Error deleting transaction:', error);
            this.showError('Failed to delete transaction. Please try again.');
        } finally {
            this.hideLoading();
        }
    }
    
    /**
     * Handle search
     */
    handleSearch() {
        const searchTerm = this.container.querySelector('#search-input').value.trim();
        if (searchTerm) {
            this.filters.search = searchTerm;
        } else {
            delete this.filters.search;
        }
        this.currentPage = 1;
        this.loadTransactions();
    }
    
    /**
     * Handle filter change
     */
    handleFilterChange() {
        const typeFilter = this.container.querySelector('#type-filter').value;
        const currencyFilter = this.container.querySelector('#currency-filter').value;
        const dateFrom = this.container.querySelector('#date-from').value;
        const dateTo = this.container.querySelector('#date-to').value;
        
        this.filters = {};
        if (typeFilter) this.filters.transaction_type = typeFilter;
        if (currencyFilter) this.filters.currency = currencyFilter;
        if (dateFrom) this.filters.date_from = dateFrom;
        if (dateTo) this.filters.date_to = dateTo;
        
        this.currentPage = 1;
        this.loadTransactions();
    }
    
    /**
     * Handle date range change
     */
    handleDateRangeChange() {
        const dateRange = this.container.querySelector('#date-range').value;
        const customDateRange = this.container.querySelector('#custom-date-range');
        
        if (dateRange === 'custom') {
            customDateRange.classList.remove('hidden');
            return;
        } else {
            customDateRange.classList.add('hidden');
            this.container.querySelector('#date-from').value = '';
            this.container.querySelector('#date-to').value = '';
        }
        
        if (dateRange) {
            const dates = this.getDateRange(dateRange);
            this.filters.date_from = dates.from;
            this.filters.date_to = dates.to;
        } else {
            delete this.filters.date_from;
            delete this.filters.date_to;
        }
        
        this.currentPage = 1;
        this.loadTransactions();
    }
    
    /**
     * Get date range based on selection
     */
    getDateRange(range) {
        const now = new Date();
        const today = new Date(now.getFullYear(), now.getMonth(), now.getDate());
        
        switch (range) {
            case 'today':
                return { from: today.toISOString().split('T')[0], to: today.toISOString().split('T')[0] };
            case 'week':
                const weekStart = new Date(today);
                weekStart.setDate(today.getDate() - today.getDay());
                return { from: weekStart.toISOString().split('T')[0], to: today.toISOString().split('T')[0] };
            case 'month':
                const monthStart = new Date(today.getFullYear(), today.getMonth(), 1);
                return { from: monthStart.toISOString().split('T')[0], to: today.toISOString().split('T')[0] };
            case 'quarter':
                const quarter = Math.floor(today.getMonth() / 3);
                const quarterStart = new Date(today.getFullYear(), quarter * 3, 1);
                return { from: quarterStart.toISOString().split('T')[0], to: today.toISOString().split('T')[0] };
            case 'year':
                const yearStart = new Date(today.getFullYear(), 0, 1);
                return { from: yearStart.toISOString().split('T')[0], to: today.toISOString().split('T')[0] };
            default:
                return { from: null, to: null };
        }
    }
    
    /**
     * Clear all filters
     */
    clearFilters() {
        this.filters = {};
        this.container.querySelector('#search-input').value = '';
        this.container.querySelector('#type-filter').value = '';
        this.container.querySelector('#currency-filter').value = '';
        this.container.querySelector('#date-range').value = '';
        this.container.querySelector('#date-from').value = '';
        this.container.querySelector('#date-to').value = '';
        this.container.querySelector('#custom-date-range').classList.add('hidden');
        
        this.currentPage = 1;
        this.loadTransactions();
    }
    
    /**
     * Handle sorting
     */
    handleSort(sortField) {
        if (this.sortBy === sortField) {
            this.sortOrder = this.sortOrder === 'asc' ? 'desc' : 'asc';
        } else {
            this.sortBy = sortField;
            this.sortOrder = 'asc';
        }
        
        this.updateSortIndicators();
        this.loadTransactions();
    }
    
    /**
     * Update sort indicators in table headers
     */
    updateSortIndicators() {
        this.container.querySelectorAll('[data-sort] .sort-indicator').forEach(indicator => {
            const header = indicator.closest('[data-sort]');
            if (header.dataset.sort === this.sortBy) {
                indicator.textContent = this.sortOrder === 'asc' ? '↑' : '↓';
            } else {
                indicator.textContent = '↕️';
            }
        });
    }
    
    /**
     * Export transactions to CSV
     */
    async exportTransactions() {
        try {
            this.showLoading();
            const csvData = await this.api.transactions.exportTransactions(this.filters);
            this.downloadCSV(csvData, 'transactions.csv');
        } catch (error) {
            console.error('Error exporting transactions:', error);
            this.showError('Failed to export transactions. Please try again.');
        } finally {
            this.hideLoading();
        }
    }
    
    /**
     * Download CSV data
     */
    downloadCSV(csvData, filename) {
        const blob = new Blob([csvData], { type: 'text/csv' });
        const url = window.URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = filename;
        document.body.appendChild(a);
        a.click();
        window.URL.revokeObjectURL(url);
        document.body.removeChild(a);
    }
    
    /**
     * Show loading state
     */
    showLoading() {
        this.isLoading = true;
        this.loadingElement?.classList.remove('hidden');
    }
    
    /**
     * Hide loading state
     */
    hideLoading() {
        this.isLoading = false;
        this.loadingElement?.classList.add('hidden');
    }
    
    /**
     * Show error message
     */
    showError(message) {
        this.errorElement.classList.remove('hidden');
        this.errorElement.querySelector('#error-message').textContent = message;
    }
    
    /**
     * Hide error message
     */
    hideError() {
        this.errorElement?.classList.add('hidden');
    }
    
    /**
     * Show success message (would need a success element in production)
     */
    showSuccessMessage(message) {
        console.log('Success:', message);
        // In production, implement a proper success notification system
    }
    
    /**
     * Render empty state
     */
    renderEmptyState() {
        this.container.querySelector('#transactions-tbody').innerHTML = '';
        this.container.querySelector('.transaction-table-container').style.display = 'none';
        this.container.querySelector('#empty-state').classList.remove('hidden');
    }
    
    /**
     * Update pagination controls
     */
    updatePagination() {
        const totalPages = Math.ceil(this.totalItems / this.itemsPerPage);
        
        // Update page info
        const from = (this.currentPage - 1) * this.itemsPerPage + 1;
        const to = Math.min(this.currentPage * this.itemsPerPage, this.totalItems);
        
        this.container.querySelector('#showing-from').textContent = from;
        this.container.querySelector('#showing-to').textContent = to;
        this.container.querySelector('#total-count').textContent = this.totalItems;
        
        // Update navigation buttons
        this.container.querySelector('#prev-page-btn').disabled = this.currentPage <= 1;
        this.container.querySelector('#next-page-btn').disabled = this.currentPage >= totalPages;
        
        // Generate page numbers
        const pageNumbers = this.container.querySelector('#page-numbers');
        pageNumbers.innerHTML = this.generatePageNumbers(totalPages);
    }
    
    /**
     * Generate page number buttons
     */
    generatePageNumbers(totalPages) {
        const maxVisible = 5;
        let start = Math.max(1, this.currentPage - Math.floor(maxVisible / 2));
        let end = Math.min(totalPages, start + maxVisible - 1);
        
        if (end - start + 1 < maxVisible) {
            start = Math.max(1, end - maxVisible + 1);
        }
        
        let html = '';
        
        for (let i = start; i <= end; i++) {
            const isActive = i === this.currentPage;
            html += `
                <button type="button" 
                        class="btn ${isActive ? 'btn-primary' : 'btn-secondary'} text-sm" 
                        onclick="transactionList.goToPage(${i})"
                        ${isActive ? 'disabled' : ''}>
                    ${i}
                </button>
            `;
        }
        
        return html;
    }
    
    /**
     * Go to specific page
     */
    goToPage(page) {
        const totalPages = Math.ceil(this.totalItems / this.itemsPerPage);
        if (page >= 1 && page <= totalPages) {
            this.currentPage = page;
            this.loadTransactions();
        }
    }
    
    /**
     * Update results count
     */
    updateResultsCount() {
        this.container.querySelector('#results-count').textContent = this.totalItems;
    }
    
    /**
     * Attach row-specific event listeners
     */
    attachRowEventListeners() {
        // Checkbox selection
        this.container.querySelectorAll('.transaction-checkbox').forEach(checkbox => {
            checkbox.addEventListener('change', (e) => {
                const transactionId = e.target.dataset.id;
                if (e.target.checked) {
                    this.selectedTransactions.add(transactionId);
                } else {
                    this.selectedTransactions.delete(transactionId);
                }
                this.updateBulkActions();
            });
        });
    }
    
    /**
     * Handle select all checkbox
     */
    handleSelectAll(checked) {
        this.container.querySelectorAll('.transaction-checkbox').forEach(checkbox => {
            checkbox.checked = checked;
            const transactionId = checkbox.dataset.id;
            if (checked) {
                this.selectedTransactions.add(transactionId);
            } else {
                this.selectedTransactions.delete(transactionId);
            }
        });
        this.updateBulkActions();
    }
    
    /**
     * Update bulk actions visibility and count
     */
    updateBulkActions() {
        const bulkActions = this.container.querySelector('#bulk-actions');
        const selectedCount = this.container.querySelector('#selected-count');
        
        if (this.selectedTransactions.size > 0) {
            bulkActions.classList.remove('hidden');
            selectedCount.textContent = this.selectedTransactions.size;
        } else {
            bulkActions.classList.add('hidden');
        }
    }
    
    /**
     * Export selected transactions
     */
    async exportSelectedTransactions() {
        if (this.selectedTransactions.size === 0) return;
        
        try {
            this.showLoading();
            const filters = { ids: Array.from(this.selectedTransactions) };
            const csvData = await this.api.transactions.exportTransactions(filters);
            this.downloadCSV(csvData, 'selected-transactions.csv');
        } catch (error) {
            console.error('Error exporting selected transactions:', error);
            this.showError('Failed to export selected transactions. Please try again.');
        } finally {
            this.hideLoading();
        }
    }
    
    /**
     * Delete selected transactions
     */
    async deleteSelectedTransactions() {
        if (this.selectedTransactions.size === 0) return;
        
        const count = this.selectedTransactions.size;
        if (!confirm(`Are you sure you want to delete ${count} selected transaction${count > 1 ? 's' : ''}? This action cannot be undone.`)) {
            return;
        }
        
        try {
            this.showLoading();
            const deletePromises = Array.from(this.selectedTransactions).map(id => 
                this.api.transactions.deleteTransaction(id)
            );
            
            await Promise.all(deletePromises);
            this.selectedTransactions.clear();
            this.updateBulkActions();
            await this.loadTransactions();
            this.showSuccessMessage(`${count} transaction${count > 1 ? 's' : ''} deleted successfully!`);
        } catch (error) {
            console.error('Error deleting selected transactions:', error);
            this.showError('Failed to delete selected transactions. Please try again.');
        } finally {
            this.hideLoading();
        }
    }
    
    /**
     * Handle items per page change
     */
    handleItemsPerPageChange() {
        this.itemsPerPage = parseInt(this.container.querySelector('#items-per-page').value);
        this.currentPage = 1;
        this.loadTransactions();
    }
    
    /**
     * Show import dialog (placeholder)
     */
    showImportDialog() {
        // This will be implemented in T023 - CSV import functionality
        alert('CSV import functionality will be implemented in the next task.');
    }
    
    /**
     * Debounce utility function
     */
    debounce(func, wait) {
        let timeout;
        return function executedFunction(...args) {
            const later = () => {
                clearTimeout(timeout);
                func(...args);
            };
            clearTimeout(timeout);
            timeout = setTimeout(later, wait);
        };
    }
}

// Export for different module systems
if (typeof module !== 'undefined' && module.exports) {
    module.exports = { TransactionListManager };
} else {
    // Make available globally for browser use
    window.TransactionListManager = TransactionListManager;
}

// Initialize transaction list when API client and container are available
if (typeof window !== 'undefined') {
    window.initializeTransactionList = function(containerId, apiClient) {
        const container = document.getElementById(containerId);
        if (container && apiClient) {
            window.transactionList = new TransactionListManager(container, apiClient);
            return window.transactionList;
        } else {
            console.error('Container or API client not found for transaction list initialization');
        }
    };
}