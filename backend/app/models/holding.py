"""Data models for ETF holdings."""

from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

PositiveDecimal = Annotated[Decimal, Field(gt=0)]
NonNegativeDecimal = Annotated[Decimal, Field(ge=0)]


class HoldingCreate(BaseModel):
    """Fields accepted when creating or replacing a holding."""

    model_config = ConfigDict(str_strip_whitespace=True)

    ticker: str = Field(min_length=1, max_length=20)
    exchange: str = Field(min_length=1, max_length=20)
    currency: Literal["CAD", "USD"]
    instrument_type: Literal["ETF", "Common Stock"] | None = None
    account: str | None = Field(default=None, min_length=1, max_length=100)
    quantity: PositiveDecimal | None = None
    average_cost: NonNegativeDecimal | None = None

    @field_validator("ticker", "exchange", mode="after")
    @classmethod
    def uppercase_identifier(cls, value: str) -> str:
        return value.upper()


class HoldingResponse(HoldingCreate):
    """Holding data returned by the API."""

    holding_id: str
    created_at: datetime
    updated_at: datetime


class MarketQuoteResponse(BaseModel):
    """A provider price and the time it was observed and cached."""

    symbol: str
    exchange: str
    currency: str
    price: Decimal
    timestamp: int
    source: str
    fetched_at: datetime


class HoldingWithQuoteResponse(HoldingResponse):
    """A stored holding with optional latest market data."""

    market_quote: MarketQuoteResponse | None = None
    quote_status: Literal["cached", "refreshed", "stale", "unavailable", "unsupported_market"]

