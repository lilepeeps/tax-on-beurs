"""
Currency conversion utilities for Belgian Stock Transaction Tax.

Provides currency conversion services using European Central Bank and fallback APIs
for converting foreign currency stock transactions to EUR for tax calculation.
"""

import logging
import asyncio
import aiohttp
import requests
from datetime import datetime, date, timedelta
from typing import Dict, Optional, Tuple, List
from xml.etree import ElementTree as ET
from decimal import Decimal, ROUND_HALF_UP
import json

from ..config.settings import CurrencyConfig
from ..models.stock_tax import CurrencyExchangeRate
from ..database.db_manager import DatabaseManager
from ..utils.logger import AuditLogger

logger = logging.getLogger(__name__)


class CurrencyConverter:
    """
    Currency conversion service for stock transactions.
    
    Handles EUR conversion using ECB rates with fallback sources and caching.
    """
    
    def __init__(self, config: CurrencyConfig, db_manager: DatabaseManager):
        self.config = config
        self.db_manager = db_manager
        self.audit_logger = AuditLogger()
        self._rate_cache: Dict[Tuple[str, date], float] = {}
        self._cache_expiry: Dict[Tuple[str, date], datetime] = {}
    
    async def get_exchange_rate(
        self, 
        from_currency: str, 
        transaction_date: date,
        to_currency: str = "EUR"
    ) -> Tuple[Optional[float], str]:
        """
        Get exchange rate for converting from_currency to to_currency on given date.
        
        Args:
            from_currency: Source currency (USD, GBP, etc.)
            transaction_date: Date for which rate is needed
            to_currency: Target currency (default EUR)
            
        Returns:
            Tuple of (exchange_rate, source) or (None, error_message)
        """
        try:
            # Return 1.0 for EUR to EUR
            if from_currency == to_currency:
                return 1.0, "No conversion needed"
            
            # Validate currencies
            if from_currency not in self.config.supported_currencies:
                return None, f"Unsupported currency: {from_currency}"
            
            # Check cache first
            cache_key = (from_currency, transaction_date)
            if self._is_cached(cache_key):
                rate = self._rate_cache[cache_key]
                self.audit_logger.log_currency_conversion(
                    from_currency, to_currency, rate, transaction_date, "Cache"
                )
                return rate, "Cache"
            
            # Check database for stored rates
            rate, source = await self._get_rate_from_db(from_currency, to_currency, transaction_date)
            if rate:
                self._cache_rate(cache_key, rate)
                return rate, source
            
            # Fetch from ECB
            rate, source = await self._fetch_ecb_rate(from_currency, to_currency, transaction_date)
            if rate:
                await self._store_rate_in_db(from_currency, to_currency, rate, transaction_date, source)
                self._cache_rate(cache_key, rate)
                return rate, source
            
            # Fallback to alternative APIs
            rate, source = await self._fetch_fallback_rate(from_currency, to_currency, transaction_date)
            if rate:
                await self._store_rate_in_db(from_currency, to_currency, rate, transaction_date, source)
                self._cache_rate(cache_key, rate)
                return rate, source
            
            return None, f"No exchange rate found for {from_currency} on {transaction_date}"
            
        except Exception as e:
            logger.error(f"Exchange rate lookup failed: {e}")
            return None, f"Exchange rate lookup error: {str(e)}"
    
    async def _get_rate_from_db(
        self, 
        from_currency: str, 
        to_currency: str, 
        rate_date: date
    ) -> Tuple[Optional[float], str]:
        """Get exchange rate from database."""
        try:
            session = self.db_manager.create_session()
            try:
                rate_record = session.query(CurrencyExchangeRate).filter_by(
                    from_currency=from_currency,
                    to_currency=to_currency,
                    rate_date=rate_date
                ).order_by(
                    CurrencyExchangeRate.is_official.desc(),
                    CurrencyExchangeRate.confidence_score.desc()
                ).first()
                
                if rate_record:
                    logger.info(f"Found stored rate: {from_currency}/{to_currency} = {rate_record.exchange_rate}")
                    return rate_record.exchange_rate, rate_record.source
                
                return None, ""
                
            finally:
                session.close()
                
        except Exception as e:
            logger.error(f"Database rate lookup failed: {e}")
            return None, f"Database error: {str(e)}"
    
    async def _store_rate_in_db(
        self, 
        from_currency: str, 
        to_currency: str, 
        rate: float, 
        rate_date: date, 
        source: str,
        is_official: bool = True
    ) -> bool:
        """Store exchange rate in database."""
        try:
            session = self.db_manager.create_session()
            try:
                # Check if rate already exists
                existing = session.query(CurrencyExchangeRate).filter_by(
                    from_currency=from_currency,
                    to_currency=to_currency,
                    rate_date=rate_date,
                    source=source
                ).first()
                
                if existing:
                    # Update existing rate
                    existing.exchange_rate = rate
                    existing.is_official = is_official
                    existing.updated_at = datetime.now()
                else:
                    # Create new rate record
                    rate_record = CurrencyExchangeRate(\n                        from_currency=from_currency,
                        to_currency=to_currency,
                        exchange_rate=rate,
                        rate_date=rate_date,
                        source=source,
                        is_official=is_official,
                        confidence_score=1.0 if is_official else 0.8
                    )
                    session.add(rate_record)
                
                session.commit()
                logger.info(f"Stored rate: {from_currency}/{to_currency} = {rate} ({source})")
                return True
                
            finally:
                session.close()
                
        except Exception as e:
            logger.error(f"Failed to store exchange rate: {e}")
            return False
    
    async def _fetch_ecb_rate(
        self, 
        from_currency: str, 
        to_currency: str, 
        rate_date: date
    ) -> Tuple[Optional[float], str]:
        """Fetch exchange rate from European Central Bank."""
        try:
            # ECB provides rates against EUR, so we handle EUR as base
            if to_currency != "EUR":
                logger.warning(f"ECB only provides rates to EUR, not {to_currency}")
                return None, "ECB rates only to EUR"
            
            # Try current rates first if date is recent
            if (date.today() - rate_date).days <= 1:
                url = "https://www.ecb.europa.eu/stats/eurofxref/eurofxref-daily.xml"
            else:
                # For historical rates, use the 90-day history file
                url = "https://www.ecb.europa.eu/stats/eurofxref/eurofxref-hist-90d.xml"
            
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=self.config.api_timeout)) as session:
                async with session.get(url) as response:
                    if response.status != 200:
                        return None, f"ECB API error: {response.status}"
                    
                    xml_content = await response.text()
                    
            # Parse XML response
            root = ET.fromstring(xml_content)
            
            # ECB XML namespace
            ns = {'ecb': 'http://www.ecb.int/vocabulary/2002-08-01/eurofxref'}
            
            # Look for rates on the specific date
            target_date_str = rate_date.strftime('%Y-%m-%d')
            
            for cube in root.findall('.//ecb:Cube[@time]', ns):
                cube_date = cube.get('time')
                
                if cube_date == target_date_str:
                    # Found the right date, now look for currency
                    for rate_cube in cube.findall('ecb:Cube[@currency]', ns):
                        currency = rate_cube.get('currency')
                        if currency == from_currency:
                            rate = float(rate_cube.get('rate'))
                            logger.info(f"ECB rate: {from_currency}/EUR = {rate}")
                            
                            self.audit_logger.log_currency_conversion(
                                from_currency, to_currency, rate, rate_date, "ECB"
                            )
                            
                            return rate, "ECB"
            
            # If exact date not found, try to find closest date
            return await self._find_closest_ecb_rate(xml_content, from_currency, rate_date)
            
        except Exception as e:
            logger.error(f"ECB rate fetch failed: {e}")
            return None, f"ECB fetch error: {str(e)}"
    
    async def _find_closest_ecb_rate(
        self, 
        xml_content: str, 
        from_currency: str, 
        target_date: date
    ) -> Tuple[Optional[float], str]:
        """Find closest available ECB rate to target date."""
        try:
            root = ET.fromstring(xml_content)
            ns = {'ecb': 'http://www.ecb.int/vocabulary/2002-08-01/eurofxref'}
            
            closest_rate = None
            closest_date = None
            min_diff = float('inf')
            
            for cube in root.findall('.//ecb:Cube[@time]', ns):
                cube_date_str = cube.get('time')
                cube_date = datetime.strptime(cube_date_str, '%Y-%m-%d').date()
                date_diff = abs((target_date - cube_date).days)
                
                if date_diff < min_diff:
                    # Check if this date has our currency
                    for rate_cube in cube.findall('ecb:Cube[@currency]', ns):
                        currency = rate_cube.get('currency')
                        if currency == from_currency:
                            closest_rate = float(rate_cube.get('rate'))
                            closest_date = cube_date
                            min_diff = date_diff
                            break
            
            if closest_rate and min_diff <= 7:  # Within a week
                logger.info(f"Using closest ECB rate from {closest_date}: {from_currency}/EUR = {closest_rate}")
                return closest_rate, f"ECB (closest: {closest_date})"
            
            return None, "No suitable ECB rate found"
            
        except Exception as e:
            logger.error(f"Closest ECB rate search failed: {e}")
            return None, str(e)
    
    async def _fetch_fallback_rate(
        self, 
        from_currency: str, 
        to_currency: str, 
        rate_date: date
    ) -> Tuple[Optional[float], str]:
        """Fetch exchange rate from fallback API sources."""
        try:
            # Try exchangerate-api.com
            rate, source = await self._fetch_exchangerate_api(from_currency, to_currency, rate_date)
            if rate:
                return rate, source
            
            # Try other fallback sources if available
            # Could add more APIs here (xe.com, currencylayer.com, etc.)
            
            return None, "All fallback sources failed"
            
        except Exception as e:
            logger.error(f"Fallback rate fetch failed: {e}")
            return None, f"Fallback error: {str(e)}"
    
    async def _fetch_exchangerate_api(
        self, 
        from_currency: str, 
        to_currency: str, 
        rate_date: date
    ) -> Tuple[Optional[float], str]:
        """Fetch rate from exchangerate-api.com."""
        try:
            # For historical rates
            date_str = rate_date.strftime('%Y-%m-%d')
            url = f"https://api.exchangerate-api.com/v4/history/{from_currency}/{date_str}"
            
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=self.config.api_timeout)) as session:
                async with session.get(url) as response:
                    if response.status != 200:
                        return None, f"ExchangeRate API error: {response.status}"
                    
                    data = await response.json()
                    
                    if 'rates' in data and to_currency in data['rates']:
                        rate = data['rates'][to_currency]
                        logger.info(f"ExchangeRate API: {from_currency}/{to_currency} = {rate}")
                        
                        self.audit_logger.log_currency_conversion(
                            from_currency, to_currency, rate, rate_date, "ExchangeRate-API"
                        )
                        
                        return rate, "ExchangeRate-API"
            
            return None, "Currency not found in ExchangeRate API"
            
        except Exception as e:
            logger.error(f"ExchangeRate API fetch failed: {e}")
            return None, f"ExchangeRate API error: {str(e)}"
    
    def convert_amount(
        self, 
        amount: float, 
        exchange_rate: float, 
        from_currency: str = "USD", 
        to_currency: str = "EUR"
    ) -> float:
        """
        Convert amount using exchange rate with proper rounding.
        
        Args:
            amount: Amount in original currency
            exchange_rate: Rate for conversion (original to target)
            from_currency: Source currency
            to_currency: Target currency
            
        Returns:
            Converted amount rounded to 2 decimal places
        """
        try:
            # Convert to Decimal for precise calculation
            amount_decimal = Decimal(str(amount))
            rate_decimal = Decimal(str(exchange_rate))
            
            # For EUR conversion, ECB rates are given as foreign currency per EUR
            # So to convert to EUR: EUR_amount = foreign_amount / rate
            if to_currency == "EUR":
                converted = amount_decimal / rate_decimal
            else:
                converted = amount_decimal * rate_decimal
            
            # Round to 2 decimal places using banker's rounding
            result = float(converted.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP))
            
            logger.debug(f"Converted {amount} {from_currency} to {result} {to_currency} (rate: {exchange_rate})")
            
            return result
            
        except Exception as e:
            logger.error(f"Amount conversion failed: {e}")
            raise ValueError(f"Currency conversion error: {str(e)}")
    
    def _is_cached(self, cache_key: Tuple[str, date]) -> bool:
        """Check if rate is cached and not expired."""
        if cache_key not in self._rate_cache:
            return False
        
        if cache_key not in self._cache_expiry:
            return False
        
        return datetime.now() < self._cache_expiry[cache_key]
    
    def _cache_rate(self, cache_key: Tuple[str, date], rate: float) -> None:
        """Cache exchange rate with expiry."""
        self._rate_cache[cache_key] = rate
        self._cache_expiry[cache_key] = datetime.now() + timedelta(seconds=self.config.rate_cache_timeout)
    
    async def validate_currency_code(self, currency: str) -> bool:
        """Validate currency code format and support."""
        if not currency or len(currency) != 3:
            return False
        
        if currency.upper() not in self.config.supported_currencies:
            return False
        
        return True
    
    async def get_supported_currencies(self) -> List[str]:
        """Get list of supported currencies."""
        return self.config.supported_currencies.copy()
    
    async def get_rate_history(
        self, 
        from_currency: str, 
        to_currency: str = "EUR",
        days: int = 30
    ) -> List[Dict[str, any]]:
        """Get exchange rate history for the past N days."""
        try:
            session = self.db_manager.create_session()
            try:
                start_date = date.today() - timedelta(days=days)
                
                rates = session.query(CurrencyExchangeRate).filter(
                    CurrencyExchangeRate.from_currency == from_currency,
                    CurrencyExchangeRate.to_currency == to_currency,
                    CurrencyExchangeRate.rate_date >= start_date
                ).order_by(CurrencyExchangeRate.rate_date.desc()).all()
                
                return [rate.to_dict() for rate in rates]
                
            finally:
                session.close()
                
        except Exception as e:
            logger.error(f"Rate history lookup failed: {e}")
            return []


# Synchronous wrapper for compatibility
class SyncCurrencyConverter:
    """Synchronous wrapper for CurrencyConverter."""
    
    def __init__(self, async_converter: CurrencyConverter):
        self.async_converter = async_converter
    
    def get_exchange_rate(self, from_currency: str, transaction_date: date, to_currency: str = "EUR") -> Tuple[Optional[float], str]:
        """Synchronous wrapper for get_exchange_rate."""
        loop = asyncio.get_event_loop()
        if loop.is_running():
            # If we're already in an async context, create a new thread
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor() as executor:
                future = executor.submit(
                    asyncio.run,
                    self.async_converter.get_exchange_rate(from_currency, transaction_date, to_currency)
                )
                return future.result()
        else:
            return asyncio.run(
                self.async_converter.get_exchange_rate(from_currency, transaction_date, to_currency)
            )
    
    def convert_amount(self, amount: float, exchange_rate: float, from_currency: str = "USD", to_currency: str = "EUR") -> float:
        """Convert amount using exchange rate."""
        return self.async_converter.convert_amount(amount, exchange_rate, from_currency, to_currency)