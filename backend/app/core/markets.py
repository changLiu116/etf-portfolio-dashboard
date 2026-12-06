"""Preserve legacy holding identity marker hashes for existing portfolios."""


def canonical_exchange(exchange: str) -> str:
    normalized = exchange.strip().upper()
    return {"NYSE ARCA": "NYSE"}.get(normalized, normalized)
