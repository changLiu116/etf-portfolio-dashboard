"""List and manage account-owned portfolios."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator

from app.core.auth import Principal, require_portfolio_user
from app.core.config import Settings, get_settings
from app.repositories.portfolios import PortfolioConflictError, PortfolioLimitError, PortfolioRepository

router = APIRouter(prefix="/portfolios", tags=["portfolios"])


class PortfolioName(BaseModel):
    name: str = Field(min_length=1, max_length=80)

    @field_validator("name")
    @classmethod
    def nonblank(cls, value: str) -> str:
        name = value.strip()
        if not name:
            raise ValueError("Portfolio name cannot be blank")
        return name


def get_portfolio_repository(settings: Annotated[Settings, Depends(get_settings)]) -> PortfolioRepository:
    return PortfolioRepository(settings.dynamodb_table_name, settings.aws_region, settings.portfolio_id)


@router.get("")
def list_portfolios(principal: Annotated[Principal, Depends(require_portfolio_user)],
                    repository: Annotated[PortfolioRepository, Depends(get_portfolio_repository)]) -> list[dict]:
    return repository.list(principal)


@router.post("", status_code=201)
def create_portfolio(body: PortfolioName, principal: Annotated[Principal, Depends(require_portfolio_user)],
                     repository: Annotated[PortfolioRepository, Depends(get_portfolio_repository)]) -> dict:
    try:
        return repository.create(principal, body.name)
    except PortfolioLimitError as exc:
        raise HTTPException(status_code=409, detail="Portfolio limit reached") from exc


@router.patch("/{portfolio_id}", status_code=204)
def rename_portfolio(portfolio_id: str, body: PortfolioName,
                     principal: Annotated[Principal, Depends(require_portfolio_user)],
                     repository: Annotated[PortfolioRepository, Depends(get_portfolio_repository)]) -> None:
    if not repository.rename(principal, portfolio_id, body.name):
        raise HTTPException(status_code=404, detail="Portfolio not found")


@router.delete("/{portfolio_id}", status_code=204)
def delete_portfolio(portfolio_id: str, principal: Annotated[Principal, Depends(require_portfolio_user)],
                     repository: Annotated[PortfolioRepository, Depends(get_portfolio_repository)]) -> None:
    try:
        if not repository.delete(principal, portfolio_id):
            raise HTTPException(status_code=404, detail="Portfolio not found")
    except PortfolioConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc) or "Portfolio changed; retry deletion") from exc
