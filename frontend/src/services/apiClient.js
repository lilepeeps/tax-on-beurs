/**
 * apiClient.js - Frontend API Client for Belgian Tax Form Browser Automation
 * 
 * Provides a comprehensive API client for communicating with the Flask backend,
 * including transaction management, form automation, and Belgian tax calculations.
 */

/**
 * API Configuration
 */
const API_CONFIG = {
    baseURL: 'http://localhost:8000',
    timeout: 30000, // 30 seconds
    retryAttempts: 3,
    retryDelay: 1000, // 1 second
    headers: {
        'Content-Type': 'application/json',
        'Accept': 'application/json'
    }
};

/**
 * HTTP Status Codes
 */
const HTTP_STATUS = {
    OK: 200,
    CREATED: 201,
    NO_CONTENT: 204,
    BAD_REQUEST: 400,
    UNAUTHORIZED: 401,
    FORBIDDEN: 403,
    NOT_FOUND: 404,
    CONFLICT: 409,
    UNPROCESSABLE_ENTITY: 422,
    INTERNAL_SERVER_ERROR: 500,
    BAD_GATEWAY: 502,
    SERVICE_UNAVAILABLE: 503
};

/**
 * Custom Error Classes
 */
class APIError extends Error {
    constructor(message, status, code, details = null) {
        super(message);
        this.name = 'APIError';
        this.status = status;
        this.code = code;
        this.details = details;
    }
}

class ValidationError extends APIError {
    constructor(message, validationErrors = []) {
        super(message, HTTP_STATUS.UNPROCESSABLE_ENTITY, 'VALIDATION_ERROR');
        this.validationErrors = validationErrors;
    }
}

class NetworkError extends APIError {
    constructor(message, originalError = null) {
        super(message, 0, 'NETWORK_ERROR');
        this.originalError = originalError;
    }
}

/**
 * Request Interceptor for adding auth and tracking
 */
class RequestInterceptor {
    constructor() {
        this.sessionId = this.generateSessionId();
        this.requestId = 0;
    }
    
    generateSessionId() {
        return 'session_' + Date.now() + '_' + Math.random().toString(36).substr(2, 9);
    }
    
    intercept(config) {
        // Add session tracking
        config.headers['X-Session-ID'] = this.sessionId;
        config.headers['X-Request-ID'] = ++this.requestId;
        
        // Add timestamp
        config.headers['X-Request-Time'] = new Date().toISOString();
        
        // Add client info
        config.headers['X-Client-Info'] = JSON.stringify({
            userAgent: navigator.userAgent,
            language: navigator.language,
            timezone: Intl.DateTimeFormat().resolvedOptions().timeZone
        });
        
        return config;
    }
}

/**
 * Response Interceptor for error handling and logging
 */
class ResponseInterceptor {
    constructor() {
        this.requestTimes = new Map();
    }
    
    onRequest(config) {
        const requestId = config.headers['X-Request-ID'];
        this.requestTimes.set(requestId, Date.now());
        return config;
    }
    
    onResponse(response, config) {
        const requestId = config.headers['X-Request-ID'];
        const startTime = this.requestTimes.get(requestId);
        
        if (startTime) {
            const duration = Date.now() - startTime;
            console.log(`API Request [${requestId}]: ${config.method?.toUpperCase()} ${config.url} - ${response.status} (${duration}ms)`);
            this.requestTimes.delete(requestId);
        }
        
        return response;
    }
    
    onError(error, config) {
        const requestId = config.headers?.['X-Request-ID'];
        const startTime = this.requestTimes.get(requestId);
        
        if (startTime) {
            const duration = Date.now() - startTime;
            console.error(`API Request Failed [${requestId}]: ${config?.method?.toUpperCase()} ${config?.url} (${duration}ms)`, error);
            this.requestTimes.delete(requestId);
        }
        
        return Promise.reject(error);
    }
}

/**
 * HTTP Client with retry logic and error handling
 */
class HTTPClient {
    constructor(baseURL = API_CONFIG.baseURL) {
        this.baseURL = baseURL;
        this.timeout = API_CONFIG.timeout;
        this.requestInterceptor = new RequestInterceptor();
        this.responseInterceptor = new ResponseInterceptor();
    }
    
    /**
     * Make HTTP request with retry logic
     */
    async request(config) {
        const fullConfig = {
            ...API_CONFIG,
            ...config,
            url: this.buildURL(config.url),
            headers: {
                ...API_CONFIG.headers,
                ...config.headers
            }
        };
        
        // Apply request interceptor
        const interceptedConfig = this.requestInterceptor.intercept(fullConfig);
        
        let lastError;
        
        for (let attempt = 0; attempt < API_CONFIG.retryAttempts; attempt++) {
            try {
                const response = await this.makeRequest(interceptedConfig);
                return this.responseInterceptor.onResponse(response, interceptedConfig);
            } catch (error) {
                lastError = error;
                
                // Don't retry for certain error types
                if (this.shouldNotRetry(error)) {
                    break;
                }
                
                // Don't retry on last attempt
                if (attempt === API_CONFIG.retryAttempts - 1) {
                    break;
                }
                
                // Wait before retry
                await this.delay(API_CONFIG.retryDelay * (attempt + 1));
            }
        }
        
        return this.responseInterceptor.onError(lastError, interceptedConfig);
    }
    
    /**
     * Make the actual HTTP request
     */
    async makeRequest(config) {
        const controller = new AbortController();
        const timeoutId = setTimeout(() => controller.abort(), this.timeout);
        
        try {
            const response = await fetch(config.url, {
                method: config.method || 'GET',
                headers: config.headers,
                body: config.data ? JSON.stringify(config.data) : undefined,
                signal: controller.signal
            });
            
            clearTimeout(timeoutId);
            
            // Parse response
            const responseData = await this.parseResponse(response);
            
            // Check if response is ok
            if (!response.ok) {
                throw this.createErrorFromResponse(response, responseData);
            }
            
            return {
                status: response.status,
                statusText: response.statusText,
                headers: response.headers,
                data: responseData
            };
            
        } catch (error) {
            clearTimeout(timeoutId);
            
            if (error.name === 'AbortError') {
                throw new NetworkError('Request timeout');
            }
            
            if (error instanceof APIError) {
                throw error;
            }
            
            throw new NetworkError('Network error occurred', error);
        }
    }
    
    /**
     * Parse response based on content type
     */
    async parseResponse(response) {
        const contentType = response.headers.get('content-type');
        
        if (contentType && contentType.includes('application/json')) {
            try {
                return await response.json();
            } catch (error) {
                return null;
            }
        }
        
        if (contentType && contentType.includes('text/')) {
            return await response.text();
        }
        
        return null;
    }
    
    /**
     * Create error from HTTP response
     */
    createErrorFromResponse(response, responseData) {
        let message = response.statusText || 'HTTP Error';
        let code = 'HTTP_ERROR';
        let details = null;
        
        if (responseData) {
            if (typeof responseData === 'object') {
                message = responseData.message || responseData.error || message;
                code = responseData.code || code;
                details = responseData.details || responseData;
                
                // Handle validation errors
                if (response.status === HTTP_STATUS.UNPROCESSABLE_ENTITY && responseData.validation_errors) {
                    return new ValidationError(message, responseData.validation_errors);
                }
            } else if (typeof responseData === 'string') {
                message = responseData;
            }
        }
        
        return new APIError(message, response.status, code, details);
    }
    
    /**
     * Build full URL
     */
    buildURL(path) {
        return path.startsWith('http') ? path : `${this.baseURL}${path}`;
    }
    
    /**
     * Check if error should not be retried
     */
    shouldNotRetry(error) {
        if (error instanceof ValidationError) return true;
        if (error instanceof APIError && error.status >= 400 && error.status < 500) return true;
        return false;
    }
    
    /**
     * Delay utility for retries
     */
    delay(ms) {
        return new Promise(resolve => setTimeout(resolve, ms));
    }
    
    // HTTP method shortcuts
    async get(url, config = {}) {
        return this.request({ ...config, method: 'GET', url });
    }
    
    async post(url, data, config = {}) {
        return this.request({ ...config, method: 'POST', url, data });
    }
    
    async put(url, data, config = {}) {
        return this.request({ ...config, method: 'PUT', url, data });
    }
    
    async patch(url, data, config = {}) {
        return this.request({ ...config, method: 'PATCH', url, data });
    }
    
    async delete(url, config = {}) {
        return this.request({ ...config, method: 'DELETE', url });
    }
}

/**
 * Transaction API Client
 * Handles all transaction-related API calls
 */
class TransactionAPIClient {
    constructor(httpClient) {
        this.http = httpClient;
        this.basePath = '/api/v1/transactions';
    }
    
    /**
     * Get all transactions
     */
    async getTransactions(params = {}) {
        const queryParams = new URLSearchParams();
        
        if (params.page) queryParams.set('page', params.page);
        if (params.limit) queryParams.set('limit', params.limit);
        if (params.sort) queryParams.set('sort', params.sort);
        if (params.filter) queryParams.set('filter', JSON.stringify(params.filter));
        if (params.search) queryParams.set('search', params.search);
        
        const url = queryParams.toString() ? `${this.basePath}?${queryParams}` : this.basePath;
        
        try {
            const response = await this.http.get(url);
            return response.data;
        } catch (error) {
            console.error('Error fetching transactions:', error);
            throw error;
        }
    }
    
    /**
     * Get single transaction by ID
     */
    async getTransaction(id) {
        try {
            const response = await this.http.get(`${this.basePath}/${id}`);
            return response.data;
        } catch (error) {
            console.error(`Error fetching transaction ${id}:`, error);
            throw error;
        }
    }
    
    /**
     * Create new transaction
     */
    async createTransaction(transactionData) {
        try {
            // Validate required fields
            this.validateTransactionData(transactionData);
            
            const response = await this.http.post(this.basePath, transactionData);
            return response.data;
        } catch (error) {
            console.error('Error creating transaction:', error);
            throw error;
        }
    }
    
    /**
     * Update existing transaction
     */
    async updateTransaction(id, transactionData) {
        try {
            const response = await this.http.put(`${this.basePath}/${id}`, transactionData);
            return response.data;
        } catch (error) {
            console.error(`Error updating transaction ${id}:`, error);
            throw error;
        }
    }
    
    /**
     * Delete transaction
     */
    async deleteTransaction(id) {
        try {
            await this.http.delete(`${this.basePath}/${id}`);
            return { success: true, id };
        } catch (error) {
            console.error(`Error deleting transaction ${id}:`, error);
            throw error;
        }
    }
    
    /**
     * Batch create transactions
     */
    async createTransactionsBatch(transactionsData) {
        try {
            const response = await this.http.post(`${this.basePath}/batch`, {
                transactions: transactionsData
            });
            return response.data;
        } catch (error) {
            console.error('Error creating transactions batch:', error);
            throw error;
        }
    }
    
    /**
     * Validate transaction data before sending
     */
    async validateTransaction(transactionData) {
        try {
            const response = await this.http.post(`${this.basePath}/validate`, transactionData);
            return response.data;
        } catch (error) {
            console.error('Error validating transaction:', error);
            throw error;
        }
    }
    
    /**
     * Calculate Belgian tax for transaction
     */
    async calculateTax(transactionData) {
        try {
            const response = await this.http.post(`${this.basePath}/calculate-tax`, transactionData);
            return response.data;
        } catch (error) {
            console.error('Error calculating tax:', error);
            throw error;
        }
    }
    
    /**
     * Export transactions to CSV
     */
    async exportTransactions(params = {}) {
        try {
            const queryParams = new URLSearchParams(params);
            const response = await this.http.get(`${this.basePath}/export?${queryParams}`, {
                headers: {
                    'Accept': 'text/csv'
                }
            });
            
            return response.data;
        } catch (error) {
            console.error('Error exporting transactions:', error);
            throw error;
        }
    }
    
    /**
     * Import transactions from CSV
     */
    async importTransactions(csvData) {
        try {
            const response = await this.http.post(`${this.basePath}/import`, {
                csv_data: csvData
            }, {
                headers: {
                    'Content-Type': 'application/json'
                }
            });
            
            return response.data;
        } catch (error) {
            console.error('Error importing transactions:', error);
            throw error;
        }
    }
    
    /**
     * Basic client-side validation
     */
    validateTransactionData(data) {
        const required = ['transaction_date', 'transaction_type', 'isin', 'quantity', 'price', 'currency', 'exchange'];
        const missing = required.filter(field => !data[field]);
        
        if (missing.length > 0) {
            throw new ValidationError(`Missing required fields: ${missing.join(', ')}`);
        }
        
        // Basic type validation
        if (isNaN(parseFloat(data.quantity)) || parseFloat(data.quantity) <= 0) {
            throw new ValidationError('Quantity must be a positive number');
        }
        
        if (isNaN(parseFloat(data.price)) || parseFloat(data.price) <= 0) {
            throw new ValidationError('Price must be a positive number');
        }
        
        // Date validation
        const transactionDate = new Date(data.transaction_date);
        if (isNaN(transactionDate.getTime())) {
            throw new ValidationError('Transaction date must be a valid date');
        }
        
        if (transactionDate > new Date()) {
            throw new ValidationError('Transaction date cannot be in the future');
        }
    }
}

/**
 * Health Check API Client
 */
class HealthAPIClient {
    constructor(httpClient) {
        this.http = httpClient;
        this.basePath = '/api/v1/health';
    }
    
    /**
     * Check API health status
     */
    async getHealth() {
        try {
            const response = await this.http.get(this.basePath);
            return response.data;
        } catch (error) {
            console.error('Error checking health:', error);
            throw error;
        }
    }
    
    /**
     * Check database connectivity
     */
    async checkDatabase() {
        try {
            const response = await this.http.get(`${this.basePath}/database`);
            return response.data;
        } catch (error) {
            console.error('Error checking database:', error);
            throw error;
        }
    }
    
    /**
     * Get system info
     */
    async getSystemInfo() {
        try {
            const response = await this.http.get(`${this.basePath}/system`);
            return response.data;
        } catch (error) {
            console.error('Error getting system info:', error);
            throw error;
        }
    }
}

/**
 * Automation API Client
 * Handles browser automation related API calls
 */
class AutomationAPIClient {
    constructor(httpClient) {
        this.http = httpClient;
        this.basePath = '/api/v1/automation';
    }
    
    /**
     * Start automation session
     */
    async startSession(sessionConfig) {
        try {
            const response = await this.http.post(`${this.basePath}/sessions`, sessionConfig);
            return response.data;
        } catch (error) {
            console.error('Error starting automation session:', error);
            throw error;
        }
    }
    
    /**
     * Get session status
     */
    async getSessionStatus(sessionId) {
        try {
            const response = await this.http.get(`${this.basePath}/sessions/${sessionId}`);
            return response.data;
        } catch (error) {
            console.error(`Error getting session ${sessionId} status:`, error);
            throw error;
        }
    }
    
    /**
     * Stop automation session
     */
    async stopSession(sessionId) {
        try {
            const response = await this.http.post(`${this.basePath}/sessions/${sessionId}/stop`);
            return response.data;
        } catch (error) {
            console.error(`Error stopping session ${sessionId}:`, error);
            throw error;
        }
    }
    
    /**
     * Get available form mappings
     */
    async getFormMappings() {
        try {
            const response = await this.http.get(`${this.basePath}/form-mappings`);
            return response.data;
        } catch (error) {
            console.error('Error getting form mappings:', error);
            throw error;
        }
    }
}

/**
 * Main API Client
 * Combines all API clients and provides a unified interface
 */
class BelgianTaxAPIClient {
    constructor(baseURL = API_CONFIG.baseURL) {
        this.http = new HTTPClient(baseURL);
        
        // Initialize API clients
        this.transactions = new TransactionAPIClient(this.http);
        this.health = new HealthAPIClient(this.http);
        this.automation = new AutomationAPIClient(this.http);
    }
    
    /**
     * Test API connectivity
     */
    async testConnection() {
        try {
            const health = await this.health.getHealth();
            return {
                connected: true,
                health: health,
                timestamp: new Date().toISOString()
            };
        } catch (error) {
            return {
                connected: false,
                error: error.message,
                timestamp: new Date().toISOString()
            };
        }
    }
    
    /**
     * Set base URL for all requests
     */
    setBaseURL(url) {
        this.http.baseURL = url;
    }
    
    /**
     * Set custom headers for all requests
     */
    setHeaders(headers) {
        Object.assign(API_CONFIG.headers, headers);
    }
    
    /**
     * Get session information
     */
    getSessionInfo() {
        return {
            sessionId: this.http.requestInterceptor.sessionId,
            requestCount: this.http.requestInterceptor.requestId,
            baseURL: this.http.baseURL
        };
    }
}

// Error types export
const APIErrors = {
    APIError,
    ValidationError,
    NetworkError
};

// Create singleton instance
const apiClient = new BelgianTaxAPIClient();

// Export for different module systems
if (typeof module !== 'undefined' && module.exports) {
    module.exports = {
        BelgianTaxAPIClient,
        APIErrors,
        apiClient,
        API_CONFIG
    };
} else {
    // Make available globally for browser use
    window.BelgianTaxAPIClient = BelgianTaxAPIClient;
    window.APIErrors = APIErrors;
    window.apiClient = apiClient;
    window.API_CONFIG = API_CONFIG;
}

// Initialize and test connection on load
if (typeof window !== 'undefined') {
    // Browser environment - test connection when DOM is ready
    document.addEventListener('DOMContentLoaded', async () => {
        try {
            const connectionTest = await apiClient.testConnection();
            console.log('API Connection Test:', connectionTest);
            
            // Dispatch custom event for connection status
            window.dispatchEvent(new CustomEvent('apiConnectionTest', {
                detail: connectionTest
            }));
        } catch (error) {
            console.warn('API connection test failed:', error);
        }
    });
}