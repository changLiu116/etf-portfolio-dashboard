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
    quote = TwelveDataClient("test-key").quote("VTI", "nyse")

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
    assert client.find_instrument_type("VTI", "NYSE", "USD") == "ETF"
    assert client.find_instrument_type("VTI", "nyse", "USD") == "ETF"
    assert client.find_instrument_type("VTI", "NYSE ARCA", "USD") is None
    assert client.find_instrument_type("VTI", "TSX", "CAD") is None


def test_quote_rejects_mismatched_exchange(monkeypatch) -> None:
    monkeypatch.setattr(
        "app.services.twelve_data.urlopen",
        lambda request, timeout: BytesIO(
            b'{"symbol":"VTI","exchange":"NASDAQ",'
            b'"currency":"USD","close":"312.45","timestamp":1760000000}'
        ),
    )
    with pytest.raises(MarketDataError, match="invalid quote"):
        TwelveDataClient("test-key").quote("VTI", "NYSE")


def test_quote_sends_nyse_arca_without_provider_alias(monkeypatch) -> None:
    def fake_urlopen(request, timeout):
        assert "exchange=NYSE+ARCA" in request.full_url
        return BytesIO(
            b'{"symbol":"VTI","exchange":"NYSE ARCA",'
            b'"currency":"USD","close":"312.45","timestamp":1760000000}'
        )

    monkeypatch.setattr("app.services.twelve_data.urlopen", fake_urlopen)
    assert TwelveDataClient("test-key").quote("VTI", "nyse arca")["exchange"] == "NYSE ARCA"
