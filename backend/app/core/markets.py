"""Normalize known exchange aliases without changing user-entered holdings."""


def canonical_exchange(exchange: str) -> str:
    return {"NYSE ARCA": "NYSE"}.get(exchange, exchange)
