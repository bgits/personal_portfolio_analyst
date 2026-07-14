import csv
import io
from contextlib import asynccontextmanager
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from portfolio_analyst import (
    build_dashboard,
    calculate_daily_return_series,
    parse_cash_flow_candidate_files,
    parse_daily_account_values,
    parse_fidelity_balance_history,
    parse_fidelity_position_files,
    parse_fidelity_positions,
    parse_monthly_history,
)
from portfolio_analyst.types import DailyReturnSeries, DashboardData, PortfolioRecord

from app.demo import demo_history, demo_holdings, demo_issues
from app.repo import PortfolioRepository

ROOT = Path(__file__).resolve().parents[3]
WEB_DIST = ROOT / "apps/web/dist"
MAX_UPLOAD_BYTES = 10 * 1024 * 1024
MAX_EVIDENCE_FILES = 20
MAX_EVIDENCE_TOTAL_BYTES = 50 * 1024 * 1024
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
        repository.get_daily_returns(portfolio_id),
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


async def _read_csv(upload: UploadFile, label: str) -> str:
    if not upload.filename or not upload.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail=f"{label} must be a CSV file")
    content = await upload.read(MAX_UPLOAD_BYTES + 1)
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail=f"{label} exceeds the 10 MB limit")
    try:
        return content.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise HTTPException(status_code=422, detail=f"{label} must be UTF-8 text") from exc


async def _read_csv_files(uploads: list[UploadFile], label: str) -> list[str]:
    if not uploads:
        raise HTTPException(status_code=400, detail=f"At least one {label} CSV is required")
    if len(uploads) > MAX_EVIDENCE_FILES:
        raise HTTPException(
            status_code=400,
            detail=f"{label} accepts at most {MAX_EVIDENCE_FILES} CSV files",
        )

    contents: list[str] = []
    total_bytes = 0
    for file_number, upload in enumerate(uploads, start=1):
        if not upload.filename or not upload.filename.lower().endswith(".csv"):
            raise HTTPException(
                status_code=400, detail=f"{label} file {file_number} must be a CSV file"
            )
        content = await upload.read(MAX_UPLOAD_BYTES + 1)
        if len(content) > MAX_UPLOAD_BYTES:
            raise HTTPException(
                status_code=413,
                detail=f"{label} file {file_number} exceeds the 10 MB limit",
            )
        total_bytes += len(content)
        if total_bytes > MAX_EVIDENCE_TOTAL_BYTES:
            raise HTTPException(
                status_code=413,
                detail=f"Combined {label} files exceed the 50 MB limit",
            )
        try:
            contents.append(content.decode("utf-8-sig"))
        except UnicodeDecodeError as exc:
            raise HTTPException(
                status_code=422, detail=f"{label} file {file_number} must be UTF-8 text"
            ) from exc
    return contents


def _flow_weight(raw: str) -> Decimal:
    try:
        weight = Decimal(raw)
    except InvalidOperation as exc:
        raise HTTPException(status_code=422, detail="Default flow weight must be numeric") from exc
    if not weight.is_finite() or not Decimal(0) <= weight <= Decimal(1):
        raise HTTPException(
            status_code=422, detail="Default flow weight must be between zero and one"
        )
    return weight


def _blocked_daily_import(series: DailyReturnSeries) -> dict[str, object]:
    issue_counts: dict[str, int] = {}
    for issue in series.issues:
        issue_counts[issue.code] = issue_counts.get(issue.code, 0) + 1
    return {
        "code": "daily_return_import_blocked",
        "message": series.detail,
        "issue_counts": dict(sorted(issue_counts.items())),
    }


async def _import_reviewed_fidelity_evidence(
    *,
    name: str,
    positions_files: list[UploadFile],
    cash_flows_files: list[UploadFile],
    account_values_file: UploadFile | None = None,
    balance_history_payload: str | None = None,
    flow_review_complete: bool,
    default_flow_weight: str,
    max_calendar_gap_days: int,
    source_label: str,
) -> DashboardData:
    positions_contents = await _read_csv_files(positions_files, "Positions")
    cash_flows_contents = await _read_csv_files(cash_flows_files, "Cash flows")
    try:
        holdings, positions_issues = parse_fidelity_position_files(positions_contents)
        if balance_history_payload is not None:
            if len(balance_history_payload.encode("utf-8")) > MAX_UPLOAD_BYTES:
                raise HTTPException(
                    status_code=413, detail="BalanceHistory response exceeds the 10 MB limit"
                )
            values, value_issues = parse_fidelity_balance_history(
                balance_history_payload, max_calendar_gap_days=max_calendar_gap_days
            )
        elif account_values_file is not None:
            account_values_content = await _read_csv(account_values_file, "Account values")
            values, value_issues = parse_daily_account_values(
                account_values_content, max_calendar_gap_days=max_calendar_gap_days
            )
        else:
            raise HTTPException(status_code=400, detail="Daily account values are required")
        candidates, flow_issues = parse_cash_flow_candidate_files(cash_flows_contents)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    daily_returns = calculate_daily_return_series(
        values,
        candidates,
        flow_review_complete=flow_review_complete,
        default_flow_weight=_flow_weight(default_flow_weight),
        input_issues=[*value_issues, *flow_issues],
    )
    if not daily_returns.available:
        raise HTTPException(status_code=422, detail=_blocked_daily_import(daily_returns))

    dated_prices = [item.price_as_of for item in holdings if item.price_as_of]
    record = repository.create_portfolio(
        name=name,
        source_label=source_label,
        snapshot_date=max(dated_prices, default=date.today()),
        holdings=holdings,
        history=[],
        issues=[*positions_issues, *daily_returns.issues],
        daily_returns=daily_returns,
    )
    return _dashboard(record.id)


@app.post("/api/portfolios/import/codex", response_model=DashboardData)
async def import_portfolio_from_codex(
    name: Annotated[str, Form(min_length=1, max_length=100)],
    positions_file: Annotated[UploadFile, File()],
    account_values_file: Annotated[UploadFile, File()],
    cash_flows_file: Annotated[UploadFile, File()],
    flow_review_complete: Annotated[bool, Form()] = False,
    default_flow_weight: Annotated[str, Form()] = "0.5",
    max_calendar_gap_days: Annotated[int, Form(ge=1, le=31)] = 4,
) -> DashboardData:
    return await _import_reviewed_fidelity_evidence(
        name=name,
        positions_files=[positions_file],
        account_values_file=account_values_file,
        cash_flows_files=[cash_flows_file],
        flow_review_complete=flow_review_complete,
        default_flow_weight=default_flow_weight,
        max_calendar_gap_days=max_calendar_gap_days,
        source_label="Fidelity via Codex · reviewed daily evidence",
    )


@app.post("/api/portfolios/import/fidelity-evidence", response_model=DashboardData)
async def import_portfolio_from_manual_evidence(
    name: Annotated[str, Form(min_length=1, max_length=100)],
    positions_files: Annotated[list[UploadFile], File()],
    cash_flows_files: Annotated[list[UploadFile], File()],
    balance_history_payload: Annotated[str, Form(min_length=2)],
    flow_review_complete: Annotated[bool, Form()] = False,
    default_flow_weight: Annotated[str, Form()] = "0.5",
    max_calendar_gap_days: Annotated[int, Form(ge=1, le=31)] = 4,
) -> DashboardData:
    return await _import_reviewed_fidelity_evidence(
        name=name,
        positions_files=positions_files,
        cash_flows_files=cash_flows_files,
        balance_history_payload=balance_history_payload,
        flow_review_complete=flow_review_complete,
        default_flow_weight=default_flow_weight,
        max_calendar_gap_days=max_calendar_gap_days,
        source_label="Fidelity manual paste · reviewed daily evidence",
    )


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
        "daily_performance": (
            "Cash-flow-reviewed daily valuation returns with date-level Modified Dietz "
            "estimates on external-flow intervals."
        ),
        "excluded": ["maximum Sharpe", "trade execution", "tax-lot optimization", "verified TWR"],
    }


if WEB_DIST.is_dir():
    app.mount("/assets", StaticFiles(directory=WEB_DIST / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def web_app(path: str) -> FileResponse:
        candidate = WEB_DIST / path
        return FileResponse(candidate if candidate.is_file() else WEB_DIST / "index.html")
