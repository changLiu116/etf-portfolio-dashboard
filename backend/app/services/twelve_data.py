"""Twelve Data quote adapter."""

import json
from decimal import Decimal, InvalidOperation
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

class MarketDataError(Exception):
    def __init__(self, status_code: int, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.message = message


class TwelveDataClient:
    def __init__(self, api_key: str) -> None:
        self._api_key = api_key

    def quote(self, symbol: str, exchange: str) -> dict[str, object]:
        query = urlencode({"symbol": symbol, "exchange": exchange.strip().upper()})
        request = Request(
            f"https://api.twelvedata.com/quote?{query}",
            headers={"Authorization": f"apikey {self._api_key}"},
        )
        try:
            with urlopen(request, timeout=10) as response:
                data = json.load(response)
        except HTTPError as exc:
            if exc.code == 429:
                raise MarketDataError(429, "Market-data rate limit reached") from exc
            raise MarketDataError(502, "Market-data provider request failed") from exc
        except (URLError, TimeoutError, json.JSONDecodeError) as exc:
            raise MarketDataError(502, "Market-data provider unavailable") from exc

        if not isinstance(data, dict):
            raise MarketDataError(502, "Market-data provider returned an invalid quote")
        if data.get("status") == "error":
            code = data.get("code")
            if code == 429:
                raise MarketDataError(429, "Market-data rate limit reached")
            if code in {400, 404}:
                raise MarketDataError(404, "Quote unavailable for this symbol")
            raise MarketDataError(502, "Market-data provider rejected the request")
        try:
            price = Decimal(str(data["close"]))
            timestamp = int(data["timestamp"])
            currency = str(data["currency"])
            returned_symbol = str(data["symbol"])
            returned_exchange = str(data["exchange"])
            if (
                not price.is_finite()
                or price <= 0
                or timestamp <= 0
                or currency.upper() != "USD"
                or returned_symbol.upper() != symbol.upper()
                or returned_exchange.strip().upper() != exchange.strip().upper()
            ):
                raise ValueError("Unexpected quote data")
        except (KeyError, TypeError, ValueError, InvalidOperation) as exc:
            raise MarketDataError(502, "Market-data provider returned an invalid quote") from exc
        return {
            "symbol": returned_symbol,
            "exchange": returned_exchange,
            "currency": currency,
            "price": price,
            "timestamp": timestamp,
            "source": "twelve_data",
        }

    def find_instrument_type(self, symbol: str, exchange: str, currency: str) -> str | None:
        """Return the type of an exact match in Twelve Data's reference catalog."""
        query = urlencode({"symbol": symbol})
        request = Request(
            f"https://api.twelvedata.com/symbol_search?{query}",
            headers={"Authorization": f"apikey {self._api_key}"},
        )
        try:
            with urlopen(request, timeout=10) as response:
                data = json.load(response)
        except HTTPError as exc:
            if exc.code == 429:
                raise MarketDataError(429, "Market-data rate limit reached") from exc
            raise MarketDataError(502, "Instrument lookup failed") from exc
        except (URLError, TimeoutError, json.JSONDecodeError) as exc:
            raise MarketDataError(502, "Instrument lookup unavailable") from exc
        if not isinstance(data, dict):
            raise MarketDataError(502, "Instrument lookup returned invalid data")
        if data.get("status") == "error":
            code = data.get("code")
            raise MarketDataError(429 if code == 429 else 502, "Instrument lookup failed")
        matches = data.get("data")
        if not isinstance(matches, list):
            raise MarketDataError(502, "Instrument lookup returned invalid data")
        expected_exchange = exchange.strip().upper()
        types = {
            item["instrument_type"]
            for item in matches
            if isinstance(item, dict)
            and str(item.get("symbol", "")).upper() == symbol.upper()
            and str(item.get("exchange", "")).strip().upper() == expected_exchange
            and str(item.get("currency", "")).upper() == currency.upper()
            and item.get("instrument_type") in {"ETF", "Common Stock"}
        }
        return next(iter(types)) if len(types) == 1 else None
