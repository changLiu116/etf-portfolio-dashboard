"""HTTP routes for ETF holdings."""

from functools import lru_cache
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status

from app.core.auth import Principal, require_portfolio_user
from app.core.config import Settings, get_settings
from app.models.holding import HoldingCreate, HoldingResponse, HoldingWithQuoteResponse
from app.repositories.holdings import (
    DuplicateHoldingError,
    HoldingConflictError,
    HoldingLimitError,
    HoldingRepository,
)
from app.api.portfolios import get_portfolio_repository
from app.repositories.portfolios import PortfolioRepository
from app.repositories.quotes import QuoteRepository
from app.repositories.market_budget import MarketCallBudget
from app.services.holding_quotes import HoldingQuoteService
from app.services.twelve_data import MarketDataError, TwelveDataClient

router = APIRouter(prefix="/holdings", tags=["holdings"], dependencies=[Depends(require_portfolio_user)])


def get_holding_repository(
    settings: Annotated[Settings, Depends(get_settings)],
    principal: Annotated[Principal, Depends(require_portfolio_user)],
    portfolios: Annotated[PortfolioRepository, Depends(get_portfolio_repository)],
    portfolio_id: Annotated[str | None, Query()] = None,
) -> HoldingRepository:
    """Build the repository using environment-based AWS configuration."""
    if portfolio_id is None:
        if principal.role == "owner":
            portfolio_id = settings.portfolio_id
        else:
            available = portfolios.list(principal)
            portfolio_id = available[0]["portfolio_id"] if available else None
    if portfolio_id is None:
        raise HTTPException(status_code=404, detail="Portfolio not found")
    if not portfolios.owns(principal, portfolio_id):
        raise HTTPException(status_code=404, detail="Portfolio not found")
    return HoldingRepository(
        table_name=settings.dynamodb_table_name,
        region_name=settings.aws_region,
        portfolio_id=portfolio_id,
        holding_limit=20 if principal.role == "visitor" else None,
        owner_sub=principal.sub,
        track_count=principal.role == "visitor" or portfolio_id != settings.portfolio_id,
    )


RepositoryDependency = Annotated[
    HoldingRepository,
    Depends(get_holding_repository),
]


@lru_cache
def get_holding_quote_service(settings: Annotated[Settings, Depends(get_settings)]) -> HoldingQuoteService:
    client = (
        TwelveDataClient(settings.twelve_data_api_key)
        if settings.twelve_data_api_key
        else None
    )
    return HoldingQuoteService(
        QuoteRepository(settings.dynamodb_table_name, settings.aws_region),
        client,
        MarketCallBudget(settings.dynamodb_table_name, settings.aws_region) if settings.environment == "np" else None,
    )


@router.post(
    "",
    response_model=HoldingResponse,
    response_model_exclude_none=True,
    status_code=status.HTTP_201_CREATED,
)
def create_holding(
    holding: HoldingCreate,
    principal: Annotated[Principal, Depends(require_portfolio_user)],
    repository: RepositoryDependency,
    quotes: Annotated[HoldingQuoteService, Depends(get_holding_quote_service)],
) -> HoldingResponse:
    if repository.has_duplicate(holding):
        raise HTTPException(status_code=409, detail="Holding already exists in this account")
    try:
        instrument_type = quotes.find_instrument_type(holding, principal.sub if principal.role == "visitor" else None)
        if instrument_type is None or (holding.instrument_type is not None and holding.instrument_type != instrument_type):
            raise HTTPException(
                status_code=422,
                detail="Ticker, exchange, and currency do not match a known instrument",
            )
        holding = holding.model_copy(update={"instrument_type": instrument_type})
        return repository.create(holding)
    except DuplicateHoldingError as exc:
        raise HTTPException(status_code=409, detail="Holding already exists in this account") from exc
    except HoldingConflictError as exc:
        raise HTTPException(status_code=409, detail="Holding changed during this request") from exc
    except HoldingLimitError as exc:
        raise HTTPException(status_code=409, detail="This portfolio already has 20 tickers") from exc
    except MarketDataError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.get(
    "",
    response_model=list[HoldingWithQuoteResponse],
    response_model_exclude_none=True,
)
def list_holdings(
    principal: Annotated[Principal, Depends(require_portfolio_user)],
    repository: RepositoryDependency,
    quotes: Annotated[HoldingQuoteService, Depends(get_holding_quote_service)],
) -> list[dict]:
    return quotes.enrich(repository.list(), principal.sub if principal.role == "visitor" else None)


@router.get(
    "/{holding_id}",
    response_model=HoldingResponse,
    response_model_exclude_none=True,
)
def get_holding(
    holding_id: UUID,
    repository: RepositoryDependency,
) -> HoldingResponse:
    holding = repository.get(str(holding_id))
    if holding is None:
        raise HTTPException(status_code=404, detail="Holding not found")
    return holding


@router.put(
    "/{holding_id}",
    response_model=HoldingResponse,
    response_model_exclude_none=True,
)
def update_holding(
    holding_id: UUID,
    holding: HoldingCreate,
    principal: Annotated[Principal, Depends(require_portfolio_user)],
    repository: RepositoryDependency,
    quotes: Annotated[HoldingQuoteService, Depends(get_holding_quote_service)],
) -> HoldingResponse:
    existing = repository.get(str(holding_id))
    if existing is None:
        raise HTTPException(status_code=404, detail="Holding not found")
    identity_changed = (existing.ticker, existing.exchange, existing.currency) != (
        holding.ticker, holding.exchange, holding.currency
    )
    type_changed = holding.instrument_type is not None and holding.instrument_type != existing.instrument_type
    if identity_changed or type_changed:
        try:
            instrument_type = quotes.find_instrument_type(holding, principal.sub if principal.role == "visitor" else None)
            if instrument_type is None or (holding.instrument_type is not None and holding.instrument_type != instrument_type):
                raise HTTPException(
                    status_code=422,
                    detail="Ticker, exchange, and currency do not match a known instrument",
                )
            holding = holding.model_copy(update={"instrument_type": instrument_type})
        except MarketDataError as exc:
            raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
    if existing.instrument_type is not None and holding.instrument_type is None:
        holding = holding.model_copy(update={"instrument_type": existing.instrument_type})
    try:
        updated_holding = repository.update(str(holding_id), holding)
    except DuplicateHoldingError as exc:
        raise HTTPException(status_code=409, detail="Holding already exists in this account") from exc
    except HoldingConflictError as exc:
        raise HTTPException(status_code=409, detail="Holding changed during this request") from exc
    if updated_holding is None:
        raise HTTPException(status_code=404, detail="Holding not found")
    return updated_holding


@router.delete("/{holding_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_holding(
    holding_id: UUID,
    repository: RepositoryDependency,
) -> Response:
    try:
        if not repository.delete(str(holding_id)):
            raise HTTPException(status_code=404, detail="Holding not found")
    except HoldingConflictError as exc:
        raise HTTPException(status_code=409, detail="Holding changed during this request") from exc
    return Response(status_code=status.HTTP_204_NO_CONTENT)

