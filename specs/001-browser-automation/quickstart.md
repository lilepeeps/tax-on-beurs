# Quickstart Guide: Belgian Tax Form Browser Automation

**Phase 1 Output** | **Date**: 2025-12-01 | **Plan**: [plan.md](./plan.md)

## Overview

This quickstart guide provides step-by-step instructions to set up and use the Belgian Tax Form Browser Automation tool for secure, localhost-based stock transaction data input and automated tax form population.

## Prerequisites

### System Requirements
- **Operating System**: Windows 10+, macOS 11+, or Linux Ubuntu 20.04+
- **Python**: Version 3.11 or higher
- **Memory**: Minimum 4GB RAM (8GB recommended)
- **Storage**: 100MB available disk space
- **Browsers**: Chrome, Firefox, or Edge installed

### Development Tools (for setup)
- **uv**: Python environment manager
- **Git**: Version control (for cloning repository)

## Installation

### Step 1: Environment Setup

```powershell
# Clone the repository
git clone https://github.com/lilepeeps/tax-on-beurs.git
cd tax-on-beurs

# Create Python virtual environment using uv
uv venv .venv

# Activate virtual environment (Windows PowerShell)
.\.venv\Scripts\Activate.ps1

# Activate virtual environment (macOS/Linux)
source .venv/bin/activate

# Install dependencies
uv pip install -r requirements.txt
```

### Step 2: Database Initialization

```powershell
# Initialize SQLite database with encryption
python -m backend.scripts.init_db

# Create default form mappings for Belgian tax forms
python -m backend.scripts.load_form_mappings --version 2024-personal-tax
```

### Step 3: Configuration

```powershell
# Copy configuration template
cp config/app_config.py.template config/app_config.py

# Edit configuration (set browser preferences, security settings)
# Default settings work for most users
```

## First-Time Usage

### Step 1: Start the Application

```powershell
# Start backend API server
python -m backend.src.main

# In a new terminal, start frontend development server (if using built frontend)
cd frontend
npm start

# Or access directly via localhost:8000 for basic interface
```

### Step 2: Access Local Interface

1. Open your web browser
2. Navigate to `http://localhost:8000`
3. You should see the "Tax Form Automation" welcome screen

### Step 3: Input Transaction Data

**Basic Transaction Entry**:

1. Click **"New Transaction"** button
2. Fill in the transaction form:
   ```
   Transaction Date: 2024-11-15
   Type: SELL
   Stock Symbol: AAPL
   Quantity: 100
   Price per Share: 150.25
   Currency: USD (will auto-convert to EUR)
   Broker Fees: 9.95
   Tax Country: USA
   ```
3. Click **"Validate & Save"**
4. Repeat for additional transactions

**Bulk Import** (Advanced):
1. Click **"Import CSV"**
2. Select CSV file with transaction data
3. Review and validate imported data
4. Save approved transactions

### Step 4: Configure Browser Automation

1. Go to **"Automation Settings"**
2. Select browser: **Chrome** (recommended for first use)
3. Set automation speed: **Normal**
4. Enable **"Show Browser Window"** for first session (disable for production)
5. Set form URL: Belgian tax authority website
6. Click **"Save Settings"**

### Step 5: Run First Automation

1. Click **"Start Automation"** 
2. System will:
   - Open your selected browser
   - Navigate to the Belgian tax form
   - Display progress indicator
3. **Monitor the Process**:
   - Watch fields being populated in real-time
   - Green checkmarks indicate successful field population
   - Red indicators show fields requiring attention
4. **Control Options**:
   - Click **"Pause"** to stop automation at any time
   - Click **"Resume"** to continue
   - Click **"Cancel"** to abort session

### Step 6: Review and Submit

1. When automation completes, review the **"Populated Form"** tab
2. Verify all fields are correctly filled
3. Check the **"Audit Log"** for any warnings or errors
4. **IMPORTANT**: Manually submit the form through your browser
   - System NEVER auto-submits for security/compliance reasons

## Daily Usage Workflow

### Quick Transaction Entry

```powershell
# Start system (if not running)
python -m backend.src.main &

# Open browser to localhost:8000
# Add new transactions
# Run automation
# Review and manually submit
```

### Batch Processing Workflow

1. **Prepare Data**: Export transactions from your broker
2. **Import**: Use CSV import feature for bulk data entry
3. **Validate**: Review all imported transactions for accuracy
4. **Automate**: Run browser automation for form population
5. **Review**: Verify populated form data
6. **Submit**: Manually submit through tax authority website

## Troubleshooting

### Common Issues

**Browser Automation Fails to Start**:
```
Error: "Browser not found"
Solution: Ensure Chrome/Firefox/Edge is installed and up to date
```

**Form Fields Not Populating**:
```
Cause: Belgian tax form structure may have changed
Solution: Check for form mapping updates or run in "debug mode"
```

**Database Connection Errors**:
```
Cause: SQLite database file permissions or corruption
Solution: Run `python -m backend.scripts.repair_db`
```

**Import Validation Errors**:
```
Cause: CSV format doesn't match expected structure
Solution: Download CSV template from Settings → Import Templates
```

### Debug Mode

Enable detailed logging for troubleshooting:

```powershell
# Start with debug logging
python -m backend.src.main --log-level DEBUG --show-browser

# Check logs
tail -f logs/automation.log
```

### Support Resources

- **Configuration Reference**: See `config/README.md`
- **API Documentation**: Available at `http://localhost:8000/docs` when running
- **Form Mapping Updates**: Check releases for Belgian tax form changes
- **Error Codes**: See `docs/error_codes.md` for detailed error explanations

## Security Notes

### Data Protection
- All data stored locally in encrypted SQLite database
- No data transmitted to external servers
- Browser automation uses isolated, temporary profiles
- Session data auto-expires after 30 days

### Best Practices
- Always run on secure, private WiFi
- Close all other browser tabs during automation
- Review populated forms carefully before submission
- Keep the application updated for security patches
- Use strong system password protection

### Compliance
- Tool designed for Belgian GDPR compliance
- Audit logs maintained for tax authority requirements
- No automated submission ensures user maintains control
- All operations logged (non-sensitive data only)

## Advanced Configuration

### Custom Form Mappings

For tax form changes or alternative forms:

```python
# Create custom form mapping
python -m backend.scripts.create_form_mapping \
  --form-version "2025-custom" \
  --mapping-file "config/custom_mappings.json"
```

### Performance Tuning

```python
# Optimize for specific browser
python -m backend.src.main \
  --browser-timeout 60 \
  --max-concurrent-sessions 1 \
  --enable-browser-cache
```

### Integration with External Tools

```python
# Export audit data for tax advisors
python -m backend.scripts.export_audit \
  --session-id "uuid" \
  --format "csv" \
  --output "audit_export.csv"
```

## Getting Help

### Self-Service
1. Check logs in `logs/` directory
2. Review error codes in documentation
3. Test with debug mode enabled
4. Verify browser and system requirements

### Support Channels
- **Documentation**: Full documentation in `docs/` directory
- **Issue Tracking**: GitHub repository issues
- **Community**: User discussions in repository discussions

---

**Next Steps**: After successful first use, review the [API Documentation](./contracts/api.yaml) for advanced integration and the [Data Model](./data-model.md) for understanding the system architecture.