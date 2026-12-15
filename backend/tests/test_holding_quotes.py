"""Exercise quote reuse and fallback without AWS or market-data calls."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal

from app.models.holding import HoldingResponse
from app.services.holding_quotes import HoldingQuoteService
from app.services.twelve_data import MarketDataError


class QuoteStore:
    def __init__(self) -> None:
        self.items = {}

    def get(self, symbol, exchange):
        return self.items.get((symbol, exchange))

    def put(self, symbol, exchange, quote):
        cached = {**quote, "fetched_at": datetime.now(UTC).isoformat()}
        self.items[(symbol, exchange)] = cached
        return cached


class QuoteClient:
    def __init__(self) -> None:
        self.calls = 0
        self.fail = False

    def quote(self, symbol, exchange):
        self.calls += 1
        if self.fail:
            raise MarketDataError(502, "Unavailable")
        return {
            "symbol": symbol, "exchange": exchange, "currency": "USD",
            "price": Decimal("100.25"), "timestamp": 1760000000,
            "source": "twelve_data",
        }


def holding(holding_id):
    now = datetime.now(UTC)
    return HoldingResponse(
        holding_id=holding_id, ticker="VTI", exchange="NYSE ARCA",
        currency="USD", created_at=now, updated_at=now,
    )


def test_duplicate_holdings_share_a_cached_quote() -> None:
    client = QuoteClient()
    service = HoldingQuoteService(QuoteStore(), client)
    first = service.enrich([holding("one"), holding("two")])
    second = service.enrich([holding("one")])

    assert client.calls == 1
    assert [item["quote_status"] for item in first] == ["refreshed", "refreshed"]
    assert second[0]["quote_status"] == "cached"


def test_quote_refreshes_after_one_hour_during_market_hours(monkeypatch) -> None:
    store = QuoteStore()
    client = QuoteClient()
    service = HoldingQuoteService(store, client)
    monkeypatch.setattr(service, "_market_open", lambda now: True)
    service.enrich([holding("one")])

    store.items[("VTI", "NYSE ARCA")]["fetched_at"] = (
        datetime.now(UTC) - timedelta(minutes=59)
    ).isoformat()
    assert service.enrich([holding("one")])[0]["quote_status"] == "cached"

    store.items[("VTI", "NYSE ARCA")]["fetched_at"] = (
        datetime.now(UTC) - timedelta(minutes=61)
    ).isoformat()
    assert service.enrich([holding("one")])[0]["quote_status"] == "refreshed"
    assert client.calls == 2


def test_provider_failure_returns_stale_quote(monkeypatch) -> None:
    store = QuoteStore()
    client = QuoteClient()
    service = HoldingQuoteService(store, client)
    service.enrich([holding("one")])
    store.items[("VTI", "NYSE ARCA")]["fetched_at"] = "2020-01-01T00:00:00+00:00"
    client.fail = True
    monkeypatch.setattr(service, "_market_open", lambda now: True)

    result = service.enrich([holding("one")])
    assert result[0]["quote_status"] == "stale"
    assert result[0]["market_quote"]["price"] == Decimal("100.25")


def test_closed_market_reuses_recent_quote_without_provider_call(monkeypatch) -> None:
    store = QuoteStore()
    client = QuoteClient()
    service = HoldingQuoteService(store, client)
    service.enrich([holding("one")])
    store.items[("VTI", "NYSE ARCA")]["fetched_at"] = (
        datetime.now(UTC) - timedelta(hours=2)
    ).isoformat()
    monkeypatch.setattr(service, "_market_open", lambda now: False)

    result = service.enrich([holding("one")])
    assert result[0]["quote_status"] == "stale"
    assert client.calls == 1


def test_closed_market_refreshes_quote_cached_days_ago(monkeypatch) -> None:
    store = QuoteStore()
    client = QuoteClient()
    service = HoldingQuoteService(store, client)
    service.enrich([holding("one")])
    store.items[("VTI", "NYSE ARCA")]["fetched_at"] = (
        datetime.now(UTC) - timedelta(days=6)
    ).isoformat()
    monkeypatch.setattr(service, "_market_open", lambda now: False)

    result = service.enrich([holding("one")])
    assert result[0]["quote_status"] == "refreshed"
    assert client.calls == 2


def test_usd_holding_on_non_us_exchange_skips_provider() -> None:
    client = QuoteClient()
    service = HoldingQuoteService(QuoteStore(), client)
    record = holding("one").model_copy(update={"exchange": "LSE"})

    result = service.enrich([record])
    assert result[0]["quote_status"] == "unsupported_market"
    assert client.calls == 0
