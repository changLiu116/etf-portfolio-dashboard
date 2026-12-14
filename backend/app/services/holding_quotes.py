"""Join stored holdings with cached or refreshed market quotes."""

from collections import deque
from datetime import UTC, datetime, time, timedelta
from threading import Lock
from zoneinfo import ZoneInfo

from app.models.holding import HoldingCreate, HoldingResponse
from app.repositories.quotes import QuoteRepository
from app.repositories.market_budget import MarketCallBudget
from app.services.twelve_data import MarketDataError, TwelveDataClient

SUPPORTED_US_EXCHANGES = {
    "NASDAQ", "NYSE", "NYSE ARCA", "NYSE AMERICAN",
    "NYSE MKT", "AMEX", "BATS", "CBOE",
}


class HoldingQuoteService:
    def __init__(self, repository: QuoteRepository, client: TwelveDataClient | None,
                 budget: MarketCallBudget | None = None) -> None:
        self._repository = repository
        self._client = client
        self._budget = budget
        self._lock = Lock()
        self._minute_calls: deque[datetime] = deque()
        self._daily_calls = 0
        self._day = datetime.now(UTC).date()

    def enrich(self, holdings: list[HoldingResponse], visitor_sub: str | None = None) -> list[dict]:
        results = []
        quotes: dict[tuple[str, str], tuple[dict | None, str]] = {}
        for holding in holdings:
            record = holding.model_dump(exclude_none=True)
            if holding.currency != "USD" or holding.exchange not in SUPPORTED_US_EXCHANGES:
                record.update(market_quote=None, quote_status="unsupported_market")
                results.append(record)
                continue
            key = (holding.ticker, holding.exchange)
            if key not in quotes:
                quotes[key] = self._quote(*key, visitor_sub=visitor_sub)
            quote, status = quotes[key]
            record.update(market_quote=quote, quote_status=status)
            results.append(record)
        return results

    def find_instrument_type(self, holding: HoldingCreate, visitor_sub: str | None = None) -> str | None:
        """Use one provider credit to identify an instrument before saving it."""
        if self._client is None:
            raise MarketDataError(503, "TWELVE_DATA_API_KEY is not configured")
        with self._lock:
            if not self._reserve_call(datetime.now(UTC)):
                raise MarketDataError(429, "Market-data rate limit reached")
            if self._budget is not None and not self._budget.reserve(visitor_sub):
                raise MarketDataError(429, "Market-data rate limit reached")
            return self._client.find_instrument_type(
                holding.ticker, holding.exchange, holding.currency
            )

    def _quote(self, symbol: str, exchange: str, visitor_sub: str | None = None) -> tuple[dict | None, str]:
        with self._lock:
            cached = self._repository.get(symbol, exchange)
            now = datetime.now(UTC)
            if cached is not None:
                fetched_at = datetime.fromisoformat(str(cached["fetched_at"]))
                if now - fetched_at < timedelta(hours=1):
                    return cached, "cached"
                # A quote can remain cached across several closed sessions.
                # Recheck old cache entries on demand so a newly added ticker
                # does not inherit a price from days earlier indefinitely.
                if not self._market_open(now) and now - fetched_at < timedelta(days=1):
                    return cached, "stale"
            if self._client is None:
                return cached, "stale" if cached else "unavailable"
            if not self._reserve_call(now):
                return cached, "stale" if cached else "unavailable"
            if self._budget is not None and not self._budget.reserve(visitor_sub):
                return cached, "stale" if cached else "unavailable"
            try:
                quote = self._client.quote(symbol, exchange)
                return self._repository.put(symbol, exchange, quote), "refreshed"
            except MarketDataError:
                return cached, "stale" if cached else "unavailable"

    def _reserve_call(self, now: datetime) -> bool:
        if self._day != now.date():
            self._day = now.date()
            self._daily_calls = 0
        while self._minute_calls and now - self._minute_calls[0] >= timedelta(minutes=1):
            self._minute_calls.popleft()
        if len(self._minute_calls) >= 8 or self._daily_calls >= 700:
            return False
        self._minute_calls.append(now)
        self._daily_calls += 1
        return True

    @staticmethod
    def _market_open(now: datetime) -> bool:
        eastern = now.astimezone(ZoneInfo("America/New_York"))
        return eastern.weekday() < 5 and time(9, 30) <= eastern.time() < time(16)
