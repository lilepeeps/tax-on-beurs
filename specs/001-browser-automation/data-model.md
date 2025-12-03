# Data Model: Belgian Tax Form Browser Automation

**Phase 1 Output** | **Date**: 2025-12-01 | **Plan**: [plan.md](./plan.md)

## Entity Overview

This data model supports the core entities identified in the feature specification to enable secure localhost data input, browser automation, and audit trail maintenance for Belgian tax form population.

## Core Entities

### TransactionData

**Purpose**: Represents stock transaction records with all information required for Belgian tax form population.

```python
class TransactionData:
    id: int                    # Primary key
    session_id: str           # Links to AutomationSession
    transaction_date: date    # Date of stock transaction
    transaction_type: str     # "BUY", "SELL", "DIVIDEND", "SPLIT"
    stock_symbol: str         # Stock identifier (e.g., "AAPL", "BEL20")
    quantity: Decimal         # Number of shares (precision required for tax calc)
    price_per_share: Decimal  # Share price in EUR (converted if needed)
    total_amount: Decimal     # Total transaction value in EUR
    currency: str             # Original currency if not EUR
    exchange_rate: Decimal    # EUR conversion rate if applicable
    broker_fees: Decimal      # Transaction fees/commissions
    tax_country: str          # Country where stock is domiciled
    created_at: datetime      # When record was created
    updated_at: datetime      # When record was last modified
    validated: bool           # Whether data passed validation
```

**Relationships**: 
- One-to-many with AutomationSession (multiple transactions per session)

**Validation Rules**:
- transaction_date must not be future date
- transaction_type must be valid enum value
- quantity and price_per_share must be positive numbers
- total_amount should equal quantity * price_per_share (within rounding tolerance)
- exchange_rate required if currency != "EUR"

**State Transitions**:
- Created → Validated → Ready for Automation

---

### FormMapping

**Purpose**: Configuration linking localhost data fields to target Belgian tax form web elements, enabling dynamic form population.

```python
class FormMapping:
    id: int                     # Primary key
    form_version: str          # Tax form version/year (e.g., "2024-personal-tax")
    field_name: str            # Logical field name (e.g., "stock_sale_total")
    css_selector: str          # Primary CSS selector for web element
    xpath_selector: str        # Backup XPath selector
    fallback_selectors: list   # JSON array of additional selector options
    data_source: str           # TransactionData field name to populate from
    data_transform: str        # Transformation function name if needed
    required: bool             # Whether field is mandatory for form completion
    validation_pattern: str    # Regex pattern for field validation
    description: str           # Human-readable description of field purpose
    created_at: datetime       # When mapping was created
    updated_at: datetime       # When mapping was last modified
    active: bool               # Whether this mapping is currently used
```

**Relationships**: 
- Used by AutomationSession for form population

**Validation Rules**:
- Either css_selector or xpath_selector must be present
- data_source must reference valid TransactionData field
- validation_pattern must be valid regex if provided

**State Transitions**:
- Created → Tested → Active/Inactive

---

### AutomationSession

**Purpose**: Manages browser automation instance with state tracking, error handling, and user control throughout the form population process.

```python
class AutomationSession:
    id: str                    # UUID primary key
    user_id: str              # Session identifier (not personal data)
    browser_type: str         # "chrome", "firefox", "edge"
    form_url: str             # Target tax form URL
    status: str               # Session status (see state transitions)
    progress_percentage: int   # Completion percentage (0-100)
    current_field: str        # Currently processing field name
    total_fields: int         # Total number of fields to populate
    completed_fields: int     # Number of successfully populated fields
    failed_fields: list       # JSON array of failed field names with errors
    automation_settings: dict # JSON object with speed, timeout settings
    error_message: str        # Current error description if any
    paused_by_user: bool      # Whether user manually paused session
    started_at: datetime      # When automation session began
    completed_at: datetime    # When session finished (success or failure)
    last_activity: datetime   # Last automation action timestamp
```

**Relationships**: 
- One-to-many with TransactionData
- One-to-many with AuditEntry

**Validation Rules**:
- browser_type must be supported browser ("chrome", "firefox", "edge")
- progress_percentage must be 0-100
- completed_fields must not exceed total_fields

**State Transitions**:
```
INITIALIZING → RUNNING → PAUSED → RUNNING
            → RUNNING → COMPLETED
            → RUNNING → FAILED
            → RUNNING → CANCELLED
```

**Business Logic**:
- User can pause/resume at any time (except FAILED/COMPLETED states)
- Session auto-expires after 1 hour of inactivity
- Browser crashes trigger FAILED state with recovery options

---

### AuditEntry

**Purpose**: Non-sensitive log record of automation actions and user decisions for compliance and debugging, excluding any personal or financial data.

```python
class AuditEntry:
    id: int                    # Primary key
    session_id: str           # Links to AutomationSession
    action_type: str          # Type of action logged
    target_field: str         # Field name being acted upon (if applicable)
    action_status: str        # "SUCCESS", "FAILED", "USER_INTERVENTION"
    error_code: str           # Standardized error code if action_status == "FAILED"
    user_action: bool         # Whether action was user-initiated
    automation_step: int      # Step number in automation sequence
    duration_ms: int          # Time taken for action in milliseconds
    browser_info: str         # Browser version and environment info
    timestamp: datetime       # When action occurred
    notes: str                # Additional context (no sensitive data)
```

**Relationships**: 
- Many-to-one with AutomationSession

**Validation Rules**:
- action_type must be valid enum value
- action_status must be valid enum value
- duration_ms must be positive integer
- notes must not contain sensitive data patterns (validated on creation)

**State Transitions**: 
- Immutable once created (append-only audit log)

## Data Relationships

```
AutomationSession (1) ←→ (many) TransactionData
AutomationSession (1) ←→ (many) AuditEntry
FormMapping (many) ←→ (many) AutomationSession [through automation logic]
```

## Security Considerations

### Data Protection
- **Encryption**: TransactionData and AutomationSession stored with SQLite encryption
- **Data Minimization**: AuditEntry excludes all sensitive financial data and personal information
- **Retention**: Transaction data automatically purged after configurable period (default: 30 days)
- **Session Isolation**: Each AutomationSession uses isolated browser profile with automatic cleanup

### GDPR Compliance
- **Purpose Limitation**: Data used only for tax form automation purpose
- **Storage Minimization**: No data transmitted externally, all processing local
- **User Control**: Users can delete all session data at any time
- **Audit Trail**: Non-sensitive operation logging supports user data requests

## Performance Optimizations

### Database Design
- **Indexing**: Composite index on (session_id, status) for AutomationSession queries
- **Partitioning**: AuditEntry table partitioned by date for efficient cleanup
- **Connection Pooling**: SQLite WAL mode for concurrent read operations

### Memory Management
- **Session Cleanup**: Automatic cleanup of completed/failed sessions after 24 hours
- **Batch Processing**: Transaction data processed in batches to limit memory usage
- **Lazy Loading**: FormMapping selectors loaded only when needed for active automation

## Data Migration Strategy

### Version Management
- **Schema Versioning**: Database schema version tracked in metadata table
- **Backward Compatibility**: New FormMapping versions support legacy form structures
- **Migration Scripts**: Automated migration for TransactionData schema changes

### Form Updates
- **Dynamic Mapping**: FormMapping allows multiple selector strategies per field
- **Graceful Degradation**: Fallback to manual field mapping when automated selectors fail
- **Configuration Updates**: FormMapping can be updated without code deployment

**Data Model Complete** - All entities support constitutional security requirements and functional specification needs.