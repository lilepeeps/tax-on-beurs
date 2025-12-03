<!-- Sync Impact Report:
Version change: Initial → 1.0.0
Added sections: Tax on Beurs Constitution with 5 core principles
Templates requiring updates: ✅ updated
Follow-up TODOs: None
-->

# Tax on Beurs Constitution

## Core Principles

### I. Security-First Development
All components MUST prioritize user data protection and system security. Tax form data is highly sensitive and requires encryption at rest and in transit. No user credentials, tax data, or personal information shall be logged or stored permanently. All browser automation MUST use secure session handling with automatic cleanup.

### II. Reliability & Error Handling
Browser automation MUST be fault-tolerant with comprehensive error handling. System MUST gracefully handle network timeouts, page load failures, and form validation errors. All operations MUST include retry mechanisms with exponential backoff. User MUST always receive clear feedback on operation status and any failures.

### III. Compliance & Auditability
All tax form interactions MUST comply with Belgian tax authority requirements and data protection regulations (GDPR). System MUST maintain audit logs of all operations (excluding sensitive data). Code MUST be documented for regulatory review. No automated submission without explicit user confirmation.

### IV. Modular Browser Automation
Browser automation MUST be built with modular, reusable components. Each form field interaction MUST be independently testable. Browser drivers and selectors MUST be configurable and easily updatable. Support multiple browsers (Chrome, Firefox, Edge) with consistent behavior.

### V. User Experience & Transparency
User interface MUST provide clear visibility into automation progress and actions taken. Users MUST maintain full control with ability to pause, review, and modify automated actions. No "black box" operations - all form population actions MUST be visible and verifiable by the user before submission.

## Security Requirements

All development MUST follow secure coding practices for handling sensitive financial data. Browser automation MUST use headless modes for production with secure session management. Dependencies MUST be regularly updated and scanned for vulnerabilities. No hardcoded credentials or API keys in source code.

## Technology Standards

Python-first development with Playwright preferred for browser automation (Selenium as fallback). Virtual environment isolation required for all development. Type hints and comprehensive docstrings mandatory. Configuration-driven approach for form field mappings and browser settings.

## Governance

This constitution supersedes all other development practices. Any changes to core principles require documentation, approval, and migration plan. All pull requests MUST verify compliance with security and reliability principles. Development complexity MUST be justified against user security and experience benefits.

**Version**: 1.0.0 | **Ratified**: 2025-12-01 | **Last Amended**: 2025-12-01
