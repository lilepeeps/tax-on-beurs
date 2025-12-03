"""
Transaction management API routes for Belgian Tax Form Browser Automation.

Provides REST API endpoints for transaction data management, validation,
and Belgian tax compliance processing with constitutional data protection.
"""

from datetime import datetime, timezone
from typing import List, Dict, Any, Optional
import uuid
import logging
from decimal import Decimal

from flask import Blueprint, request, jsonify, current_app
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from marshmallow import Schema, fields, ValidationError, validates, validates_schema

from ...models.transaction import TransactionData, TransactionType, ValidationStatus
from ...models.stock_tax import InstrumentType, ExchangeType
from ...services.data_validator import DataValidationService
from ...database.db_manager import DatabaseManager
from ...utils.logger import get_logger, audit_log
from ...utils.currency_converter import CurrencyConverter
from ...config.settings import get_settings

logger = get_logger(__name__)

# Create Blueprint
transactions_bp = Blueprint('transactions', __name__, url_prefix='/api/v1/transactions')

# Rate limiting
limiter = Limiter(
    app=None,  # Will be initialized in app factory
    key_func=get_remote_address,
    default_limits=["200 per day", "50 per hour"]
)


class TransactionSchema(Schema):
    """Schema for transaction data validation and serialization."""
    
    # Core transaction fields
    transaction_date = fields.DateTime(required=True)
    transaction_type = fields.Str(required=True, validate=lambda x: x in [t.value for t in TransactionType])
    stock_symbol = fields.Str(required=True, validate=lambda x: len(x) <= 20)
    instrument_name = fields.Str(required=True)
    instrument_type = fields.Str(required=True, validate=lambda x: x in [t.value for t in InstrumentType])
    
    # Exchange information
    exchange_name = fields.Str(required=True)
    exchange_type = fields.Str(required=True, validate=lambda x: x in [t.value for t in ExchangeType])
    market_identifier_code = fields.Str(allow_none=True, validate=lambda x: len(x) == 4 if x else True)
    
    # Financial data
    quantity = fields.Float(required=True, validate=lambda x: x > 0)
    price_per_share = fields.Float(required=True, validate=lambda x: x > 0)
    total_amount = fields.Float(allow_none=True)
    
    # Currency and conversion
    original_currency = fields.Str(required=True, validate=lambda x: len(x) == 3)
    exchange_rate = fields.Float(allow_none=True)
    exchange_rate_source = fields.Str(allow_none=True)
    original_amount = fields.Float(allow_none=True)
    
    # Optional fields
    isin_code = fields.Str(allow_none=True, validate=lambda x: len(x) == 12 if x else True)
    broker_fees = fields.Float(missing=0.0, validate=lambda x: x >= 0)
    transaction_fees = fields.Float(missing=0.0, validate=lambda x: x >= 0)
    currency_conversion_fees = fields.Float(missing=0.0, validate=lambda x: x >= 0)
    withholding_tax = fields.Float(missing=0.0, validate=lambda x: x >= 0)
    data_source = fields.Str(missing="api")
    
    @validates('transaction_date')
    def validate_transaction_date(self, value):
        """Validate transaction date is not in future."""
        if value.date() > datetime.now().date():
            raise ValidationError("Transaction date cannot be in the future")
    
    @validates_schema
    def validate_currency_consistency(self, data, **kwargs):
        """Validate currency conversion requirements."""
        if data.get('original_currency') != 'EUR' and not data.get('exchange_rate'):
            raise ValidationError("Exchange rate required for non-EUR transactions", field_name='exchange_rate')


class TransactionResponseSchema(Schema):
    """Schema for transaction response serialization."""
    
    transaction_id = fields.Str()
    transaction_date = fields.DateTime()
    transaction_type = fields.Str()
    stock_symbol = fields.Str()
    instrument_name = fields.Str()
    instrument_type = fields.Str()
    exchange_name = fields.Str()
    exchange_type = fields.Str()
    quantity = fields.Float()
    price_per_share = fields.Float()
    total_amount = fields.Float()
    original_currency = fields.Str()
    validation_status = fields.Str()
    final_tax_amount = fields.Float(allow_none=True)
    created_at = fields.DateTime()


# Initialize schemas
transaction_schema = TransactionSchema()
transaction_response_schema = TransactionResponseSchema()
transactions_response_schema = TransactionResponseSchema(many=True)


@transactions_bp.route('/', methods=['POST'])
@limiter.limit("10 per minute")
def create_transaction():
    """
    Create a new transaction record.
    
    Validates data, calculates taxes, converts currency if needed,
    and stores with constitutional compliance.
    """
    try:
        # Validate request data
        if not request.is_json:
            return jsonify({"error": "Request must be JSON"}), 400
        
        data = request.get_json()
        if not data:
            return jsonify({"error": "Empty request body"}), 400
        
        # Validate with schema
        try:
            validated_data = transaction_schema.load(data)
        except ValidationError as err:
            audit_log("transaction_validation_failed", {"errors": err.messages})
            return jsonify({"error": "Validation failed", "details": err.messages}), 400
        
        # Create database session
        db_manager = DatabaseManager()
        session = db_manager.get_session()
        
        try:
            # Create transaction instance
            transaction = TransactionData(**validated_data)
            
            # Apply constitutional compliance
            transaction.apply_constitutional_compliance()
            
            # Currency conversion if needed
            if transaction.original_currency != "EUR":
                converter = CurrencyConverter()
                rate = converter.get_exchange_rate(
                    transaction.original_currency, 
                    "EUR", 
                    transaction.transaction_date
                )
                
                if rate:
                    transaction.convert_to_eur(rate, converter.last_source_used)
                else:
                    return jsonify({
                        "error": "Currency conversion failed",
                        "details": f"Could not get exchange rate for {transaction.original_currency} to EUR"
                    }), 400
            else:
                # For EUR transactions
                transaction.total_amount = transaction.calculate_total_amount()
                transaction.exchange_rate = 1.0
                transaction.exchange_rate_source = "No conversion needed"
            
            # Calculate stock transaction tax
            config = get_settings()
            if not transaction.calculate_stock_transaction_tax(config.stock_tax):
                return jsonify({
                    "error": "Tax calculation failed",
                    "details": "Could not calculate Belgian stock transaction tax"
                }), 400
            
            # Validate transaction
            validator = DataValidationService(config)
            validation_result = validator.validate_transaction(transaction)
            
            # Check validation status
            if validation_result["validation_status"] == ValidationStatus.INVALID.value:
                audit_log("transaction_invalid", {
                    "transaction_id": transaction.transaction_id,
                    "issues": validation_result.get("issues", [])
                })
                return jsonify({
                    "error": "Transaction validation failed",
                    "validation_result": validation_result
                }), 400
            
            # Save to database
            session.add(transaction)
            session.commit()
            
            # Audit log successful creation
            audit_log("transaction_created", {
                "transaction_id": transaction.transaction_id,
                "stock_symbol": transaction.stock_symbol,
                "transaction_type": transaction.transaction_type,
                "total_amount": transaction.total_amount,
                "validation_status": transaction.validation_status.value
            })
            
            # Return response
            response_data = transaction_response_schema.dump(transaction)
            response_data["validation_result"] = validation_result
            
            return jsonify({
                "status": "success",
                "transaction": response_data
            }), 201
        
        except Exception as e:
            session.rollback()
            logger.error(f"Transaction creation failed: {e}")
            audit_log("transaction_creation_error", {"error": str(e)})
            raise
        
        finally:
            session.close()
    
    except Exception as e:
        logger.error(f"Create transaction error: {e}")
        return jsonify({"error": "Internal server error"}), 500


@transactions_bp.route('/', methods=['GET'])
@limiter.limit("50 per minute")
def list_transactions():
    """
    List transactions with filtering and pagination.
    
    Query parameters:
    - limit: Number of results (default: 50, max: 100)
    - offset: Offset for pagination (default: 0)
    - symbol: Filter by stock symbol
    - transaction_type: Filter by transaction type
    - validation_status: Filter by validation status
    - date_from: Filter by minimum date (ISO format)
    - date_to: Filter by maximum date (ISO format)
    """
    try:
        # Parse query parameters
        limit = min(int(request.args.get('limit', 50)), 100)
        offset = int(request.args.get('offset', 0))
        symbol = request.args.get('symbol')
        transaction_type = request.args.get('transaction_type')
        validation_status = request.args.get('validation_status')
        date_from = request.args.get('date_from')
        date_to = request.args.get('date_to')
        
        # Create database session
        db_manager = DatabaseManager()
        session = db_manager.get_session()
        
        try:
            # Build query
            query = session.query(TransactionData)
            
            # Apply filters
            if symbol:
                query = query.filter(TransactionData.stock_symbol.ilike(f"%{symbol}%"))
            
            if transaction_type:
                query = query.filter(TransactionData.transaction_type == transaction_type.upper())
            
            if validation_status:
                query = query.filter(TransactionData.validation_status == validation_status.upper())
            
            if date_from:
                try:
                    date_from_parsed = datetime.fromisoformat(date_from)
                    query = query.filter(TransactionData.transaction_date >= date_from_parsed)
                except ValueError:
                    return jsonify({"error": "Invalid date_from format (use ISO format)"}), 400
            
            if date_to:
                try:
                    date_to_parsed = datetime.fromisoformat(date_to)
                    query = query.filter(TransactionData.transaction_date <= date_to_parsed)
                except ValueError:
                    return jsonify({"error": "Invalid date_to format (use ISO format)"}), 400
            
            # Get total count for pagination
            total_count = query.count()
            
            # Apply pagination and ordering
            transactions = query.order_by(TransactionData.created_at.desc()).offset(offset).limit(limit).all()
            
            # Serialize results
            transactions_data = transactions_response_schema.dump(transactions)
            
            # Audit log
            audit_log("transactions_listed", {
                "count": len(transactions),
                "filters": {
                    "symbol": symbol,
                    "transaction_type": transaction_type,
                    "validation_status": validation_status
                }
            })
            
            return jsonify({
                "status": "success",
                "transactions": transactions_data,
                "pagination": {
                    "total_count": total_count,
                    "limit": limit,
                    "offset": offset,
                    "has_more": offset + limit < total_count
                }
            }), 200
        
        finally:
            session.close()
    
    except ValueError as e:
        return jsonify({"error": f"Invalid parameter: {e}"}), 400
    except Exception as e:
        logger.error(f"List transactions error: {e}")
        return jsonify({"error": "Internal server error"}), 500


@transactions_bp.route('/<transaction_id>', methods=['GET'])
@limiter.limit("100 per minute")
def get_transaction(transaction_id: str):
    """Get a specific transaction by ID."""
    try:
        # Validate transaction ID format
        try:
            uuid.UUID(transaction_id)
        except ValueError:
            return jsonify({"error": "Invalid transaction ID format"}), 400
        
        # Create database session
        db_manager = DatabaseManager()
        session = db_manager.get_session()
        
        try:
            # Find transaction
            transaction = session.query(TransactionData).filter(
                TransactionData.transaction_id == transaction_id
            ).first()
            
            if not transaction:
                return jsonify({"error": "Transaction not found"}), 404
            
            # Serialize with full details
            response_data = transaction_response_schema.dump(transaction)
            
            # Add additional details
            response_data.update({
                "isin_code": transaction.isin_code,
                "market_identifier_code": transaction.market_identifier_code,
                "exchange_rate": transaction.exchange_rate,
                "exchange_rate_source": transaction.exchange_rate_source,
                "broker_fees": transaction.broker_fees,
                "transaction_fees": transaction.transaction_fees,
                "applicable_tax_rate": transaction.applicable_tax_rate,
                "calculated_tax": transaction.calculated_tax,
                "validation_errors": transaction.validation_errors,
                "data_completeness_score": transaction.data_completeness_score,
                "constitutional_compliance_verified": transaction.constitutional_compliance_verified
            })
            
            # Audit log
            audit_log("transaction_viewed", {"transaction_id": transaction_id})
            
            return jsonify({
                "status": "success",
                "transaction": response_data
            }), 200
        
        finally:
            session.close()
    
    except Exception as e:
        logger.error(f"Get transaction error: {e}")
        return jsonify({"error": "Internal server error"}), 500


@transactions_bp.route('/<transaction_id>', methods=['PUT'])
@limiter.limit("20 per minute")
def update_transaction(transaction_id: str):
    """Update an existing transaction."""
    try:
        # Validate transaction ID format
        try:
            uuid.UUID(transaction_id)
        except ValueError:
            return jsonify({"error": "Invalid transaction ID format"}), 400
        
        # Validate request data
        if not request.is_json:
            return jsonify({"error": "Request must be JSON"}), 400
        
        data = request.get_json()
        if not data:
            return jsonify({"error": "Empty request body"}), 400
        
        # Create database session
        db_manager = DatabaseManager()
        session = db_manager.get_session()
        
        try:
            # Find existing transaction
            transaction = session.query(TransactionData).filter(
                TransactionData.transaction_id == transaction_id
            ).first()
            
            if not transaction:
                return jsonify({"error": "Transaction not found"}), 404
            
            # Validate update data
            try:
                validated_data = transaction_schema.load(data, partial=True)
            except ValidationError as err:
                return jsonify({"error": "Validation failed", "details": err.messages}), 400
            
            # Update fields
            for field, value in validated_data.items():
                setattr(transaction, field, value)
            
            # Update timestamp
            transaction.updated_at = datetime.now(timezone.utc)
            
            # Recalculate if financial data changed
            financial_fields = ['quantity', 'price_per_share', 'broker_fees', 'transaction_fees']
            if any(field in validated_data for field in financial_fields):
                transaction.total_amount = transaction.calculate_total_amount()
                
                # Recalculate tax
                config = get_settings()
                transaction.calculate_stock_transaction_tax(config.stock_tax)
            
            # Revalidate transaction
            validator = DataValidationService()
            validation_result = validator.validate_transaction(transaction)
            
            # Save changes
            session.commit()
            
            # Audit log
            audit_log("transaction_updated", {
                "transaction_id": transaction_id,
                "updated_fields": list(validated_data.keys()),
                "validation_status": transaction.validation_status.value
            })
            
            # Return response
            response_data = transaction_response_schema.dump(transaction)
            response_data["validation_result"] = validation_result
            
            return jsonify({
                "status": "success",
                "transaction": response_data
            }), 200
        
        except Exception as e:
            session.rollback()
            logger.error(f"Transaction update failed: {e}")
            raise
        
        finally:
            session.close()
    
    except Exception as e:
        logger.error(f"Update transaction error: {e}")
        return jsonify({"error": "Internal server error"}), 500


@transactions_bp.route('/<transaction_id>', methods=['DELETE'])
@limiter.limit("10 per minute")
def delete_transaction(transaction_id: str):
    """Delete a transaction (with constitutional compliance logging)."""
    try:
        # Validate transaction ID format
        try:
            uuid.UUID(transaction_id)
        except ValueError:
            return jsonify({"error": "Invalid transaction ID format"}), 400
        
        # Create database session
        db_manager = DatabaseManager()
        session = db_manager.get_session()
        
        try:
            # Find transaction
            transaction = session.query(TransactionData).filter(
                TransactionData.transaction_id == transaction_id
            ).first()
            
            if not transaction:
                return jsonify({"error": "Transaction not found"}), 404
            
            # Store info for audit before deletion
            audit_info = {
                "transaction_id": transaction_id,
                "stock_symbol": transaction.stock_symbol,
                "transaction_type": transaction.transaction_type,
                "total_amount": transaction.total_amount,
                "created_at": transaction.created_at.isoformat()
            }
            
            # Delete transaction
            session.delete(transaction)
            session.commit()
            
            # Audit log deletion
            audit_log("transaction_deleted", audit_info)
            
            return jsonify({
                "status": "success",
                "message": "Transaction deleted successfully"
            }), 200
        
        except Exception as e:
            session.rollback()
            logger.error(f"Transaction deletion failed: {e}")
            raise
        
        finally:
            session.close()
    
    except Exception as e:
        logger.error(f"Delete transaction error: {e}")
        return jsonify({"error": "Internal server error"}), 500


@transactions_bp.route('/validate/<transaction_id>', methods=['POST'])
@limiter.limit("30 per minute")
def validate_transaction_endpoint(transaction_id: str):
    """Revalidate a specific transaction."""
    try:
        # Validate transaction ID format
        try:
            uuid.UUID(transaction_id)
        except ValueError:
            return jsonify({"error": "Invalid transaction ID format"}), 400
        
        # Create database session
        db_manager = DatabaseManager()
        session = db_manager.get_session()
        
        try:
            # Find transaction
            transaction = session.query(TransactionData).filter(
                TransactionData.transaction_id == transaction_id
            ).first()
            
            if not transaction:
                return jsonify({"error": "Transaction not found"}), 404
            
            # Run validation
            validator = DataValidationService()
            validation_result = validator.validate_transaction(transaction)
            
            # Save updated validation status
            session.commit()
            
            # Audit log
            audit_log("transaction_validated", {
                "transaction_id": transaction_id,
                "validation_status": validation_result["validation_status"],
                "overall_score": validation_result["overall_score"]
            })
            
            return jsonify({
                "status": "success",
                "validation_result": validation_result
            }), 200
        
        finally:
            session.close()
    
    except Exception as e:
        logger.error(f"Validate transaction error: {e}")
        return jsonify({"error": "Internal server error"}), 500


@transactions_bp.route('/batch/validate', methods=['POST'])
@limiter.limit("5 per minute")
def validate_batch():
    """Validate multiple transactions in a batch."""
    try:
        # Validate request
        if not request.is_json:
            return jsonify({"error": "Request must be JSON"}), 400
        
        data = request.get_json()
        if not data or 'transaction_ids' not in data:
            return jsonify({"error": "transaction_ids required"}), 400
        
        transaction_ids = data['transaction_ids']
        if not isinstance(transaction_ids, list) or len(transaction_ids) > 50:
            return jsonify({"error": "transaction_ids must be a list with max 50 items"}), 400
        
        # Create database session
        db_manager = DatabaseManager()
        session = db_manager.get_session()
        
        try:
            # Find transactions
            transactions = session.query(TransactionData).filter(
                TransactionData.transaction_id.in_(transaction_ids)
            ).all()
            
            if not transactions:
                return jsonify({"error": "No transactions found"}), 404
            
            # Run batch validation
            validator = DataValidationService()
            batch_result = validator.validate_batch(transactions)
            
            # Save updated validation statuses
            session.commit()
            
            # Audit log
            audit_log("transactions_batch_validated", {
                "transaction_count": len(transactions),
                "statistics": batch_result["batch_statistics"]
            })
            
            return jsonify({
                "status": "success",
                "batch_result": batch_result
            }), 200
        
        finally:
            session.close()
    
    except Exception as e:
        logger.error(f"Batch validate error: {e}")
        return jsonify({"error": "Internal server error"}), 500


@transactions_bp.route('/duplicates', methods=['GET'])
@limiter.limit("10 per minute")
def check_duplicates():
    """Check for potential duplicate transactions."""
    try:
        # Get parameters
        limit = min(int(request.args.get('limit', 100)), 500)
        
        # Create database session
        db_manager = DatabaseManager()
        session = db_manager.get_session()
        
        try:
            # Get recent transactions for duplicate checking
            transactions = session.query(TransactionData).order_by(
                TransactionData.created_at.desc()
            ).limit(limit).all()
            
            # Check for duplicates
            validator = DataValidationService()
            duplicates = validator.check_duplicate_transactions(transactions)
            
            # Audit log
            audit_log("duplicates_checked", {
                "transactions_checked": len(transactions),
                "duplicates_found": len(duplicates)
            })
            
            return jsonify({
                "status": "success",
                "duplicates": duplicates,
                "summary": {
                    "transactions_checked": len(transactions),
                    "duplicates_found": len(duplicates)
                }
            }), 200
        
        finally:
            session.close()
    
    except Exception as e:
        logger.error(f"Check duplicates error: {e}")
        return jsonify({"error": "Internal server error"}), 500


@transactions_bp.errorhandler(ValidationError)
def handle_validation_error(e):
    """Handle Marshmallow validation errors."""
    return jsonify({"error": "Validation failed", "details": e.messages}), 400


@transactions_bp.errorhandler(429)
def handle_rate_limit_exceeded(e):
    """Handle rate limit exceeded errors."""
    return jsonify({"error": "Rate limit exceeded", "message": str(e)}), 429