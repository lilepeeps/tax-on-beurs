"""
API routes package for Belgian Tax Form Browser Automation.

Provides RESTful API endpoints for transaction management,
automation control, and Belgian tax compliance processing.
"""

from flask import Blueprint
from .transactions import transactions_bp

# Main API blueprint
api_bp = Blueprint('api', __name__, url_prefix='/api')

# Register sub-blueprints
api_bp.register_blueprint(transactions_bp)

__all__ = ['api_bp', 'transactions_bp']