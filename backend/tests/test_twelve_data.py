"""Test the internal market-data adapter without spending API credits."""

from io import BytesIO

from app.services.twelve_data import TwelveDataClient


def test_quote_uses_provider_timestamp_and_currency(monkeypatch) -> None:
    def fake_urlopen(request, timeout):
        assert request.get_header("Authorization") == "apikey test-key"
        assert "symbol=VTI" in request.full_url
        assert "exchange=NYSE+ARCA" in request.full_url
        return BytesIO(
            b'{"symbol":"VTI","exchange":"NYSE ARCA",'
            b'"currency":"USD","close":"312.45","timestamp":1760000000}'
        )

    monkeypatch.setattr("app.services.twelve_data.urlopen", fake_urlopen)
    quote = TwelveDataClient("test-key").quote("VTI", "NYSE ARCA")

    assert str(quote["price"]) == "312.45"
    assert quote["currency"] == "USD"
    assert quote["timestamp"] == 1760000000
