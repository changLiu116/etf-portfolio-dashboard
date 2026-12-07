"""FastAPI application entry point."""

from typing import Annotated

from fastapi import Depends, FastAPI, Request
from fastapi.responses import JSONResponse

from app.api.holdings import router as holdings_router
from app.api.portfolios import router as portfolios_router
from app.core.auth import Principal, require_portfolio_user
from app.repositories.portfolios import AccountExpiredError

app = FastAPI(title="ETF Portfolio Dashboard API")
app.include_router(holdings_router)
app.include_router(portfolios_router)


@app.exception_handler(AccountExpiredError)
def expired_account(_request: Request, _error: AccountExpiredError) -> JSONResponse:
    return JSONResponse(status_code=410, content={"detail": "This visitor account has expired after seven days of inactivity"})


@app.get("/me")
def get_me(principal: Annotated[Principal, Depends(require_portfolio_user)]) -> dict[str, str]:
    return {"role": principal.role}


@app.get("/health")
def get_health() -> dict[str, str]:
    """Report whether the API process is running."""
    return {"status": "ok"}

