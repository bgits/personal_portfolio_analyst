import csv
import io
from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from portfolio_analyst import build_dashboard, parse_fidelity_positions, parse_monthly_history
from portfolio_analyst.types import DashboardData, PortfolioRecord

from app.demo import demo_history, demo_holdings, demo_issues
from app.repo import PortfolioRepository

ROOT = Path(__file__).resolve().parents[3]
WEB_DIST = ROOT / "apps/web/dist"
MAX_UPLOAD_BYTES = 10 * 1024 * 1024
repository = PortfolioRepository()


@asynccontextmanager
async def lifespan(_: FastAPI):
    repository.ensure_schema()
    if not repository.list_portfolios():
        repository.create_portfolio(
            "Illustrative growth portfolio",
            "Synthetic demo",
            date(2026, 7, 10),
            demo_holdings(),
            demo_history(),
            demo_issues(),
            is_demo=True,
        )
    yield


app = FastAPI(
    title="Portfolio Analyst API",
    version="0.1.0",
    description="Typed ingestion and deterministic portfolio analytics",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:5173", "http://localhost:5173"],
    allow_credentials=False,
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok", "storage": "sqlite", "analysis": "deterministic"}


@app.get("/api/portfolios", response_model=list[PortfolioRecord])
def list_portfolios() -> list[PortfolioRecord]:
    return repository.list_portfolios()


def _dashboard(portfolio_id: str) -> DashboardData:
    portfolio = repository.get_portfolio(portfolio_id)
    if portfolio is None:
        raise HTTPException(status_code=404, detail="Portfolio not found")
    return build_dashboard(
        portfolio,
        repository.get_holdings(portfolio_id),
        repository.get_history(portfolio_id),
        repository.get_issues(portfolio_id),
    )


@app.get("/api/portfolios/{portfolio_id}/dashboard", response_model=DashboardData)
def dashboard(portfolio_id: str) -> DashboardData:
    return _dashboard(portfolio_id)


@app.post("/api/portfolios/import", response_model=DashboardData)
async def import_portfolio(
    name: Annotated[str, Form(min_length=1, max_length=100)],
    positions_file: Annotated[UploadFile, File()],
    history_file: Annotated[UploadFile | None, File()] = None,
) -> DashboardData:
    if not positions_file.filename or not positions_file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Positions must be a CSV file")
    if (
        history_file
        and history_file.filename
        and not history_file.filename.lower().endswith(".csv")
    ):
        raise HTTPException(status_code=400, detail="History must be a CSV file")
    try:
        positions_bytes = await positions_file.read(MAX_UPLOAD_BYTES + 1)
        if len(positions_bytes) > MAX_UPLOAD_BYTES:
            raise HTTPException(status_code=413, detail="Positions file exceeds the 10 MB limit")
        positions_content = positions_bytes.decode("utf-8-sig")
        holdings, issues = parse_fidelity_positions(positions_content)
        history = []
        if history_file and history_file.filename:
            history_bytes = await history_file.read(MAX_UPLOAD_BYTES + 1)
            if len(history_bytes) > MAX_UPLOAD_BYTES:
                raise HTTPException(status_code=413, detail="History file exceeds the 10 MB limit")
            history_content = history_bytes.decode("utf-8-sig")
            history, history_issues = parse_monthly_history(history_content)
            issues.extend(history_issues)
    except (UnicodeDecodeError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    dated_prices = [item.price_as_of for item in holdings if item.price_as_of]
    record = repository.create_portfolio(
        name=name,
        source_label=f"Fidelity CSV · {positions_file.filename}",
        snapshot_date=max(dated_prices, default=date.today()),
        holdings=holdings,
        history=history,
        issues=issues,
    )
    return _dashboard(record.id)


@app.get("/api/portfolios/{portfolio_id}/holdings.csv")
def export_holdings(portfolio_id: str) -> StreamingResponse:
    dashboard_data = _dashboard(portfolio_id)
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(
        ["symbol", "name", "market_value", "weight", "risk_contribution", "security_type"]
    )
    for item in dashboard_data.holdings:
        writer.writerow(
            [
                item.symbol,
                item.name,
                item.market_value,
                item.weight,
                item.risk_contribution,
                item.security_type,
            ]
        )
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{portfolio_id}-holdings.csv"'},
    )


@app.get("/api/methodology")
def methodology() -> dict[str, object]:
    return {
        "risk_model": "proxy_covariance_v1",
        "risk_detail": "Type-based volatility priors with regularized constant correlations.",
        "performance": "Modified Dietz estimate when validated monthly history is supplied.",
        "excluded": ["maximum Sharpe", "trade execution", "tax-lot optimization", "verified TWR"],
    }


if WEB_DIST.is_dir():
    app.mount("/assets", StaticFiles(directory=WEB_DIST / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def web_app(path: str) -> FileResponse:
        candidate = WEB_DIST / path
        return FileResponse(candidate if candidate.is_file() else WEB_DIST / "index.html")
