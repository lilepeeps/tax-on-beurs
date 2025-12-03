"""
Data validation service for Belgian Tax Form Browser Automation.

Provides comprehensive validation for transaction data, Belgian tax compliance
checks, data quality assessment, and constitutional compliance verification.
"""

from datetime import datetime, date, timezone, timedelta
from typing import List, Dict, Any, Optional, Set, Tuple
from decimal import Decimal, ROUND_HALF_UP
import re
import logging
from dataclasses import dataclass
from enum import Enum

from ..models.transaction import TransactionData, TransactionType, ValidationStatus
from ..models.stock_tax import InstrumentType, ExchangeType, Currency
from ..config.settings import get_settings
from ..utils.currency_converter import CurrencyConverter

logger = logging.getLogger(__name__)


class SeverityLevel(str, Enum):
    """Validation error severity levels."""
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"
    CRITICAL = "CRITICAL"


@dataclass
class ValidationResult:
    """Validation result with severity and context."""
    field: str
    message: str
    severity: SeverityLevel
    code: str
    details: Optional[Dict[str, Any]] = None


@dataclass
class DataQualityReport:
    """Data quality assessment report."""
    completeness_score: float
    accuracy_score: float
    consistency_score: float
    overall_score: float
    issues_found: List[ValidationResult]
    recommendations: List[str]


class BelgianTaxValidator:
    """Validator for Belgian tax compliance requirements."""
    
    # Belgian tax authority validation patterns
    BELGIAN_EXCHANGES = {
        "EURONEXT BRUSSELS", "BME", "BRUSSELS"
    }
    
    SUPPORTED_CURRENCIES = {
        "EUR", "USD", "GBP", "CHF", "JPY", "CAD", "AUD", "SEK", "NOK", "DKK"
    }
    
    # ISIN pattern: 2 letters + 10 alphanumeric
    ISIN_PATTERN = re.compile(r'^[A-Z]{2}[A-Z0-9]{9}[0-9]$')
    
    # MIC code pattern: 4 letters
    MIC_PATTERN = re.compile(r'^[A-Z]{4}$')
    
    def __init__(self, config=None):
        """Initialize validator with configuration."""
        self.config = config or get_settings()
        self.currency_converter = CurrencyConverter()
    
    def validate_transaction_date(self, transaction: TransactionData) -> List[ValidationResult]:
        """Validate transaction date constraints."""
        results = []
        
        if not transaction.transaction_date:
            results.append(ValidationResult(
                field="transaction_date",
                message="Transaction date is required",
                severity=SeverityLevel.ERROR,
                code="DATE_REQUIRED"
            ))
            return results
        
        # Check if date is in the future
        if transaction.transaction_date.date() > date.today():
            results.append(ValidationResult(
                field="transaction_date",
                message="Transaction date cannot be in the future",
                severity=SeverityLevel.ERROR,
                code="DATE_FUTURE"
            ))
        
        # Check if date is too old (more than 10 years)
        ten_years_ago = datetime.now(timezone.utc) - timedelta(days=3650)
        if transaction.transaction_date < ten_years_ago:
            results.append(ValidationResult(
                field="transaction_date",
                message="Transaction date is older than 10 years",
                severity=SeverityLevel.WARNING,
                code="DATE_TOO_OLD"
            ))
        
        # Check if date is on weekend (informational)
        if transaction.transaction_date.weekday() >= 5:  # Saturday = 5, Sunday = 6
            results.append(ValidationResult(
                field="transaction_date",
                message="Transaction date is on weekend",
                severity=SeverityLevel.INFO,
                code="DATE_WEEKEND"
            ))
        
        return results
    
    def validate_instrument_data(self, transaction: TransactionData) -> List[ValidationResult]:
        """Validate instrument identification and classification."""
        results = []
        
        # Stock symbol validation
        if not transaction.stock_symbol:
            results.append(ValidationResult(
                field="stock_symbol",
                message="Stock symbol is required",
                severity=SeverityLevel.ERROR,
                code="SYMBOL_REQUIRED"
            ))
        elif len(transaction.stock_symbol) > 20:
            results.append(ValidationResult(
                field="stock_symbol",
                message="Stock symbol too long (max 20 characters)",
                severity=SeverityLevel.ERROR,
                code="SYMBOL_TOO_LONG"
            ))
        
        # Instrument name validation
        if not transaction.instrument_name:
            results.append(ValidationResult(
                field="instrument_name",
                message="Instrument name is required",
                severity=SeverityLevel.ERROR,
                code="INSTRUMENT_NAME_REQUIRED"
            ))
        
        # Instrument type validation
        if not transaction.instrument_type:
            results.append(ValidationResult(
                field="instrument_type",
                message="Instrument type is required",
                severity=SeverityLevel.ERROR,
                code="INSTRUMENT_TYPE_REQUIRED"
            ))
        elif transaction.instrument_type not in [t.value for t in InstrumentType]:
            results.append(ValidationResult(
                field="instrument_type",
                message=f"Invalid instrument type: {transaction.instrument_type}",
                severity=SeverityLevel.ERROR,
                code="INSTRUMENT_TYPE_INVALID"
            ))
        
        # ISIN validation
        if transaction.isin_code:
            if not self.ISIN_PATTERN.match(transaction.isin_code):
                results.append(ValidationResult(
                    field="isin_code",
                    message="Invalid ISIN code format",
                    severity=SeverityLevel.ERROR,
                    code="ISIN_INVALID_FORMAT"
                ))
            else:
                # ISIN check digit validation
                if not self._validate_isin_checksum(transaction.isin_code):
                    results.append(ValidationResult(
                        field="isin_code",
                        message="Invalid ISIN checksum",
                        severity=SeverityLevel.ERROR,
                        code="ISIN_INVALID_CHECKSUM"
                    ))
        
        return results
    
    def validate_exchange_data(self, transaction: TransactionData) -> List[ValidationResult]:
        """Validate exchange information."""
        results = []
        
        # Exchange name validation
        if not transaction.exchange_name:
            results.append(ValidationResult(
                field="exchange_name",
                message="Exchange name is required",
                severity=SeverityLevel.ERROR,
                code="EXCHANGE_NAME_REQUIRED"
            ))
        
        # Exchange type validation
        if not transaction.exchange_type:
            results.append(ValidationResult(
                field="exchange_type",
                message="Exchange type is required",
                severity=SeverityLevel.ERROR,
                code="EXCHANGE_TYPE_REQUIRED"
            ))
        elif transaction.exchange_type not in [t.value for t in ExchangeType]:
            results.append(ValidationResult(
                field="exchange_type",
                message=f"Invalid exchange type: {transaction.exchange_type}",
                severity=SeverityLevel.ERROR,
                code="EXCHANGE_TYPE_INVALID"
            ))
        
        # MIC code validation
        if transaction.market_identifier_code:
            if not self.MIC_PATTERN.match(transaction.market_identifier_code):
                results.append(ValidationResult(
                    field="market_identifier_code",
                    message="Invalid MIC code format (must be 4 letters)",
                    severity=SeverityLevel.WARNING,
                    code="MIC_INVALID_FORMAT"
                ))
        
        # Belgian exchange classification check
        if (transaction.exchange_type == ExchangeType.BELGIAN.value and 
            transaction.exchange_name.upper() not in self.BELGIAN_EXCHANGES):
            results.append(ValidationResult(
                field="exchange_name",
                message="Exchange name doesn't match Belgian classification",
                severity=SeverityLevel.WARNING,
                code="EXCHANGE_CLASSIFICATION_MISMATCH",
                details={"belgian_exchanges": list(self.BELGIAN_EXCHANGES)}
            ))
        
        return results
    
    def validate_financial_data(self, transaction: TransactionData) -> List[ValidationResult]:
        """Validate financial amounts and calculations."""
        results = []
        
        # Quantity validation
        if not transaction.quantity or transaction.quantity <= 0:
            results.append(ValidationResult(
                field="quantity",
                message="Quantity must be positive",
                severity=SeverityLevel.ERROR,
                code="QUANTITY_INVALID"
            ))
        
        # Price validation
        if not transaction.price_per_share or transaction.price_per_share <= 0:
            results.append(ValidationResult(
                field="price_per_share",
                message="Price per share must be positive",
                severity=SeverityLevel.ERROR,
                code="PRICE_INVALID"
            ))
        
        # Total amount validation
        if transaction.total_amount is not None and transaction.total_amount < 0:
            results.append(ValidationResult(
                field="total_amount",
                message="Total amount cannot be negative",
                severity=SeverityLevel.ERROR,
                code="TOTAL_AMOUNT_NEGATIVE"
            ))
        
        # Calculation consistency check
        if all([transaction.quantity, transaction.price_per_share, transaction.total_amount]):
            calculated_total = transaction.calculate_total_amount()
            if abs(transaction.total_amount - calculated_total) > 0.01:
                results.append(ValidationResult(
                    field="total_amount",
                    message=f"Total amount inconsistent with calculation (expected: {calculated_total})",
                    severity=SeverityLevel.ERROR,
                    code="TOTAL_AMOUNT_INCONSISTENT",
                    details={"calculated": calculated_total, "provided": transaction.total_amount}
                ))
        
        # Fee validation
        fees = [transaction.broker_fees, transaction.transaction_fees, transaction.currency_conversion_fees]
        for i, fee in enumerate(fees):
            if fee and fee < 0:
                field_names = ["broker_fees", "transaction_fees", "currency_conversion_fees"]
                results.append(ValidationResult(
                    field=field_names[i],
                    message=f"{field_names[i]} cannot be negative",
                    severity=SeverityLevel.ERROR,
                    code="FEE_NEGATIVE"
                ))
        
        return results
    
    def validate_currency_data(self, transaction: TransactionData) -> List[ValidationResult]:
        """Validate currency and exchange rate data."""
        results = []
        
        # Currency code validation
        if not transaction.original_currency:
            results.append(ValidationResult(
                field="original_currency",
                message="Original currency is required",
                severity=SeverityLevel.ERROR,
                code="CURRENCY_REQUIRED"
            ))
        elif transaction.original_currency not in self.SUPPORTED_CURRENCIES:
            results.append(ValidationResult(
                field="original_currency",
                message=f"Unsupported currency: {transaction.original_currency}",
                severity=SeverityLevel.ERROR,
                code="CURRENCY_UNSUPPORTED",
                details={"supported_currencies": list(self.SUPPORTED_CURRENCIES)}
            ))
        
        # Exchange rate validation for non-EUR transactions
        if transaction.original_currency != "EUR":
            if not transaction.exchange_rate:
                results.append(ValidationResult(
                    field="exchange_rate",
                    message="Exchange rate required for non-EUR transactions",
                    severity=SeverityLevel.ERROR,
                    code="EXCHANGE_RATE_REQUIRED"
                ))
            elif transaction.exchange_rate <= 0:
                results.append(ValidationResult(
                    field="exchange_rate",
                    message="Exchange rate must be positive",
                    severity=SeverityLevel.ERROR,
                    code="EXCHANGE_RATE_INVALID"
                ))
            
            # Exchange rate date validation
            if not transaction.exchange_rate_date:
                results.append(ValidationResult(
                    field="exchange_rate_date",
                    message="Exchange rate date required for currency conversion",
                    severity=SeverityLevel.WARNING,
                    code="EXCHANGE_RATE_DATE_MISSING"
                ))
            elif transaction.exchange_rate_date > datetime.now(timezone.utc):
                results.append(ValidationResult(
                    field="exchange_rate_date",
                    message="Exchange rate date cannot be in the future",
                    severity=SeverityLevel.ERROR,
                    code="EXCHANGE_RATE_DATE_FUTURE"
                ))
        
        return results
    
    def validate_tax_calculation(self, transaction: TransactionData) -> List[ValidationResult]:
        """Validate stock transaction tax calculation."""
        results = []
        
        # Tax calculation requirement check
        if transaction.transaction_type in [TransactionType.BUY, TransactionType.SELL]:
            if transaction.applicable_tax_rate is None:
                results.append(ValidationResult(
                    field="applicable_tax_rate",
                    message="Tax rate calculation required for buy/sell transactions",
                    severity=SeverityLevel.ERROR,
                    code="TAX_RATE_REQUIRED"
                ))
            
            if transaction.calculated_tax is None:
                results.append(ValidationResult(
                    field="calculated_tax",
                    message="Tax calculation required for buy/sell transactions",
                    severity=SeverityLevel.ERROR,
                    code="TAX_CALCULATION_REQUIRED"
                ))
            
            if transaction.final_tax_amount is None:
                results.append(ValidationResult(
                    field="final_tax_amount",
                    message="Final tax amount required for buy/sell transactions",
                    severity=SeverityLevel.ERROR,
                    code="FINAL_TAX_REQUIRED"
                ))
        
        # Tax rate validation
        if transaction.applicable_tax_rate is not None:
            if transaction.applicable_tax_rate < 0 or transaction.applicable_tax_rate > 1:
                results.append(ValidationResult(
                    field="applicable_tax_rate",
                    message="Tax rate must be between 0 and 1 (0% to 100%)",
                    severity=SeverityLevel.ERROR,
                    code="TAX_RATE_OUT_OF_RANGE"
                ))
        
        # Tax amount validation
        if all([transaction.calculated_tax, transaction.final_tax_amount]):
            if transaction.final_tax_amount > transaction.calculated_tax:
                results.append(ValidationResult(
                    field="final_tax_amount",
                    message="Final tax amount cannot exceed calculated tax",
                    severity=SeverityLevel.ERROR,
                    code="FINAL_TAX_EXCEEDS_CALCULATED"
                ))
        
        return results
    
    def validate_belgian_compliance(self, transaction: TransactionData) -> List[ValidationResult]:
        """Validate Belgian tax authority compliance requirements."""
        results = []
        
        # Constitutional compliance check
        if not transaction.constitutional_compliance_verified:
            results.append(ValidationResult(
                field="constitutional_compliance_verified",
                message="Constitutional compliance not verified",
                severity=SeverityLevel.ERROR,
                code="CONSTITUTIONAL_COMPLIANCE_MISSING"
            ))
        
        # Data minimization check
        if not transaction.data_minimization_applied:
            results.append(ValidationResult(
                field="data_minimization_applied",
                message="Data minimization principles not applied",
                severity=SeverityLevel.WARNING,
                code="DATA_MINIMIZATION_MISSING"
            ))
        
        # Audit trail requirements
        if not transaction.created_at:
            results.append(ValidationResult(
                field="created_at",
                message="Creation timestamp required for audit trail",
                severity=SeverityLevel.ERROR,
                code="AUDIT_TIMESTAMP_MISSING"
            ))
        
        # Data source tracking
        if not transaction.data_source:
            results.append(ValidationResult(
                field="data_source",
                message="Data source tracking recommended for audit purposes",
                severity=SeverityLevel.INFO,
                code="DATA_SOURCE_MISSING"
            ))
        
        return results
    
    def _validate_isin_checksum(self, isin_code: str) -> bool:
        """Validate ISIN check digit using mod-10 algorithm."""
        try:
            # Convert letters to numbers (A=10, B=11, ..., Z=35)
            numeric_string = ""
            for char in isin_code[:-1]:  # Exclude check digit
                if char.isalpha():
                    numeric_string += str(ord(char) - ord('A') + 10)
                else:
                    numeric_string += char
            
            # Calculate check digit
            total = 0
            reverse = True
            for digit in reversed(numeric_string):
                num = int(digit)
                if reverse:
                    num *= 2
                    if num > 9:
                        num = (num // 10) + (num % 10)
                total += num
                reverse = not reverse
            
            check_digit = (10 - (total % 10)) % 10
            return str(check_digit) == isin_code[-1]
        
        except Exception:
            return False


class DataQualityAssessment:
    """Data quality assessment and scoring service."""
    
    def __init__(self, validator: BelgianTaxValidator):
        """Initialize with validator instance."""
        self.validator = validator
    
    def assess_completeness(self, transaction: TransactionData) -> float:
        """Assess data completeness (0.0 to 1.0)."""
        return transaction.validate_data_completeness()
    
    def assess_accuracy(self, transaction: TransactionData) -> Tuple[float, List[ValidationResult]]:
        """Assess data accuracy based on validation results."""
        all_results = []
        
        # Run all validations
        all_results.extend(self.validator.validate_transaction_date(transaction))
        all_results.extend(self.validator.validate_instrument_data(transaction))
        all_results.extend(self.validator.validate_exchange_data(transaction))
        all_results.extend(self.validator.validate_financial_data(transaction))
        all_results.extend(self.validator.validate_currency_data(transaction))
        all_results.extend(self.validator.validate_tax_calculation(transaction))
        
        # Calculate accuracy score
        if not all_results:
            return 1.0, []
        
        error_count = sum(1 for r in all_results if r.severity in [SeverityLevel.ERROR, SeverityLevel.CRITICAL])
        warning_count = sum(1 for r in all_results if r.severity == SeverityLevel.WARNING)
        
        # Weighted scoring: errors -0.2, warnings -0.1
        accuracy_score = max(0.0, 1.0 - (error_count * 0.2) - (warning_count * 0.1))
        
        return accuracy_score, all_results
    
    def assess_consistency(self, transaction: TransactionData) -> float:
        """Assess internal data consistency."""
        consistency_issues = 0
        total_checks = 0
        
        # Check calculation consistency
        total_checks += 1
        if all([transaction.quantity, transaction.price_per_share, transaction.total_amount]):
            calculated = transaction.calculate_total_amount()
            if abs(transaction.total_amount - calculated) > 0.01:
                consistency_issues += 1
        
        # Check currency consistency
        total_checks += 1
        if transaction.original_currency == "EUR" and transaction.exchange_rate and transaction.exchange_rate != 1.0:
            consistency_issues += 1
        
        # Check tax calculation consistency
        total_checks += 1
        if all([transaction.calculated_tax, transaction.final_tax_amount]):
            if transaction.final_tax_amount > transaction.calculated_tax + 0.01:
                consistency_issues += 1
        
        # Check instrument type consistency with exchange
        total_checks += 1
        if (transaction.instrument_type == InstrumentType.STOCK.value and 
            transaction.exchange_type == ExchangeType.BELGIAN.value):
            # This is expected, no issue
            pass
        
        return max(0.0, 1.0 - (consistency_issues / total_checks)) if total_checks > 0 else 1.0
    
    def generate_report(self, transaction: TransactionData) -> DataQualityReport:
        """Generate comprehensive data quality report."""
        # Assess all dimensions
        completeness_score = self.assess_completeness(transaction)
        accuracy_score, accuracy_issues = self.assess_accuracy(transaction)
        consistency_score = self.assess_consistency(transaction)
        
        # Calculate overall score (weighted average)
        overall_score = (completeness_score * 0.4 + accuracy_score * 0.4 + consistency_score * 0.2)
        
        # Generate recommendations
        recommendations = []
        
        if completeness_score < 0.8:
            recommendations.append("Improve data completeness by filling missing fields")
        
        if accuracy_score < 0.8:
            recommendations.append("Review and correct validation errors")
        
        if consistency_score < 0.8:
            recommendations.append("Check for internal data consistency issues")
        
        if not transaction.isin_code:
            recommendations.append("Consider adding ISIN code for better instrument identification")
        
        if not transaction.market_identifier_code:
            recommendations.append("Consider adding MIC code for better exchange identification")
        
        return DataQualityReport(
            completeness_score=completeness_score,
            accuracy_score=accuracy_score,
            consistency_score=consistency_score,
            overall_score=overall_score,
            issues_found=accuracy_issues,
            recommendations=recommendations
        )


class DataValidationService:
    """Main data validation service for transaction processing."""
    
    def __init__(self, config=None):
        """Initialize validation service with configuration."""
        self.config = config or get_settings()
        self.belgian_validator = BelgianTaxValidator(config)
        self.quality_assessor = DataQualityAssessment(self.belgian_validator)
    
    def validate_transaction(self, transaction: TransactionData) -> Dict[str, Any]:
        """
        Perform comprehensive validation of a transaction.
        
        Returns validation report with status, errors, and recommendations.
        """
        try:
            # Run all validation checks
            all_issues = []
            
            # Core validation
            all_issues.extend(self.belgian_validator.validate_transaction_date(transaction))
            all_issues.extend(self.belgian_validator.validate_instrument_data(transaction))
            all_issues.extend(self.belgian_validator.validate_exchange_data(transaction))
            all_issues.extend(self.belgian_validator.validate_financial_data(transaction))
            all_issues.extend(self.belgian_validator.validate_currency_data(transaction))
            all_issues.extend(self.belgian_validator.validate_tax_calculation(transaction))
            all_issues.extend(self.belgian_validator.validate_belgian_compliance(transaction))
            
            # Generate data quality report
            quality_report = self.quality_assessor.generate_report(transaction)
            
            # Determine overall validation status
            has_critical = any(issue.severity == SeverityLevel.CRITICAL for issue in all_issues)
            has_errors = any(issue.severity == SeverityLevel.ERROR for issue in all_issues)
            
            if has_critical:
                status = ValidationStatus.INVALID
            elif has_errors:
                status = ValidationStatus.INVALID
            elif any(issue.severity == SeverityLevel.WARNING for issue in all_issues):
                status = ValidationStatus.NEEDS_REVIEW
            else:
                status = ValidationStatus.VALID
            
            # Update transaction validation fields
            transaction.validation_status = status
            transaction.validation_errors = {issue.field: issue.message for issue in all_issues if issue.severity in [SeverityLevel.ERROR, SeverityLevel.CRITICAL]}
            transaction.validated_at = datetime.now(timezone.utc)
            transaction.data_completeness_score = quality_report.completeness_score
            
            return {
                "transaction_id": transaction.transaction_id,
                "validation_status": status.value,
                "overall_score": quality_report.overall_score,
                "quality_scores": {
                    "completeness": quality_report.completeness_score,
                    "accuracy": quality_report.accuracy_score,
                    "consistency": quality_report.consistency_score
                },
                "issues": [
                    {
                        "field": issue.field,
                        "message": issue.message,
                        "severity": issue.severity.value,
                        "code": issue.code,
                        "details": issue.details
                    } for issue in all_issues
                ],
                "recommendations": quality_report.recommendations,
                "validated_at": transaction.validated_at.isoformat()
            }
            
        except Exception as e:
            logger.error(f"Validation failed for transaction {transaction.transaction_id}: {e}")
            transaction.validation_status = ValidationStatus.INVALID
            transaction.validation_errors = {"validation_error": str(e)}
            
            return {
                "transaction_id": transaction.transaction_id,
                "validation_status": ValidationStatus.INVALID.value,
                "overall_score": 0.0,
                "error": str(e),
                "validated_at": datetime.now(timezone.utc).isoformat()
            }
    
    def validate_batch(self, transactions: List[TransactionData]) -> Dict[str, Any]:
        """Validate multiple transactions and provide batch statistics."""
        results = []
        stats = {
            "total": len(transactions),
            "valid": 0,
            "invalid": 0,
            "needs_review": 0,
            "average_score": 0.0
        }
        
        total_score = 0.0
        
        for transaction in transactions:
            result = self.validate_transaction(transaction)
            results.append(result)
            
            # Update statistics
            status = result["validation_status"]
            if status == ValidationStatus.VALID.value:
                stats["valid"] += 1
            elif status == ValidationStatus.INVALID.value:
                stats["invalid"] += 1
            else:
                stats["needs_review"] += 1
            
            total_score += result.get("overall_score", 0.0)
        
        stats["average_score"] = total_score / len(transactions) if transactions else 0.0
        
        return {
            "batch_statistics": stats,
            "validation_results": results
        }
    
    def check_duplicate_transactions(self, transactions: List[TransactionData]) -> List[Dict[str, Any]]:
        """Check for potential duplicate transactions."""
        duplicates = []
        
        for i, trans1 in enumerate(transactions):
            for j, trans2 in enumerate(transactions[i+1:], start=i+1):
                if self._are_potential_duplicates(trans1, trans2):
                    duplicates.append({
                        "transaction_1": trans1.transaction_id,
                        "transaction_2": trans2.transaction_id,
                        "similarity_score": self._calculate_similarity(trans1, trans2),
                        "matching_fields": self._get_matching_fields(trans1, trans2)
                    })
        
        return duplicates
    
    def _are_potential_duplicates(self, trans1: TransactionData, trans2: TransactionData) -> bool:
        """Check if two transactions are potential duplicates."""
        # Same date, symbol, and type
        if (trans1.transaction_date.date() == trans2.transaction_date.date() and
            trans1.stock_symbol == trans2.stock_symbol and
            trans1.transaction_type == trans2.transaction_type):
            
            # Similar quantities (within 1% or exactly matching)
            qty_diff = abs(trans1.quantity - trans2.quantity)
            qty_similarity = qty_diff < 0.01 or qty_diff / max(trans1.quantity, trans2.quantity) < 0.01
            
            if qty_similarity:
                return True
        
        return False
    
    def _calculate_similarity(self, trans1: TransactionData, trans2: TransactionData) -> float:
        """Calculate similarity score between transactions (0.0 to 1.0)."""
        matches = 0
        total_fields = 0
        
        # Check key fields
        fields_to_compare = [
            'transaction_date', 'stock_symbol', 'transaction_type',
            'quantity', 'price_per_share', 'exchange_name'
        ]
        
        for field in fields_to_compare:
            total_fields += 1
            val1 = getattr(trans1, field, None)
            val2 = getattr(trans2, field, None)
            
            if val1 == val2:
                matches += 1
            elif field in ['quantity', 'price_per_share'] and val1 and val2:
                # Allow small differences for numeric fields
                if abs(val1 - val2) / max(val1, val2) < 0.01:
                    matches += 0.8  # Partial match for similar amounts
        
        return matches / total_fields if total_fields > 0 else 0.0
    
    def _get_matching_fields(self, trans1: TransactionData, trans2: TransactionData) -> List[str]:
        """Get list of exactly matching fields between transactions."""
        matching = []
        
        fields_to_check = [
            'transaction_date', 'stock_symbol', 'transaction_type',
            'exchange_name', 'instrument_type', 'original_currency'
        ]
        
        for field in fields_to_check:
            val1 = getattr(trans1, field, None)
            val2 = getattr(trans2, field, None)
            if val1 == val2:
                matching.append(field)
        
        return matching