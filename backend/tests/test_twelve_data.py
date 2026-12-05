"""Test the internal market-data adapter without spending API credits."""

from io import BytesIO

import pytest

from app.services.twelve_data import MarketDataError, TwelveDataClient


def test_quote_uses_provider_timestamp_and_currency(monkeypatch) -> None:
    def fake_urlopen(request, timeout):
        assert request.get_header("Authorization") == "apikey test-key"
        assert "symbol=VTI" in request.full_url
        assert "exchange=NYSE" in request.full_url
        return BytesIO(
            b'{"symbol":"VTI","exchange":"NYSE",'
            b'"currency":"USD","close":"312.45","timestamp":1760000000}'
        )

    monkeypatch.setattr("app.services.twelve_data.urlopen", fake_urlopen)
    quote = TwelveDataClient("test-key").quote("VTI", "NYSE ARCA")

    assert str(quote["price"]) == "312.45"
    assert quote["currency"] == "USD"
    assert quote["timestamp"] == 1760000000


def test_instrument_lookup_requires_exact_symbol_exchange_and_currency(monkeypatch) -> None:
    def fake_urlopen(request, timeout):
        assert "symbol=VTI" in request.full_url
        return BytesIO(
            b'{"status":"ok","data":['
            b'{"symbol":"VTI","exchange":"NYSE","currency":"USD","instrument_type":"ETF"},'
            b'{"symbol":"VTI","exchange":"NEO","currency":"CAD","instrument_type":"Common Stock"}]}'
        )

    monkeypatch.setattr("app.services.twelve_data.urlopen", fake_urlopen)
    client = TwelveDataClient("test-key")
    assert client.instrument_exists("VTI", "NYSE ARCA", "USD")
    assert not client.instrument_exists("VTI", "TSX", "CAD")


def test_quote_rejects_mismatched_exchange(monkeypatch) -> None:
    monkeypatch.setattr(
        "app.services.twelve_data.urlopen",
        lambda request, timeout: BytesIO(
            b'{"symbol":"VTI","exchange":"NASDAQ",'
            b'"currency":"USD","close":"312.45","timestamp":1760000000}'
        ),
    )
    with pytest.raises(MarketDataError, match="invalid quote"):
        TwelveDataClient("test-key").quote("VTI", "NYSE ARCA")
