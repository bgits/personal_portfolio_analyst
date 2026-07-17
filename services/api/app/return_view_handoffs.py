import csv
import hashlib
import io
import json
import math
import os
import secrets
import shutil
import tempfile
import threading
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Literal
from urllib.parse import urlencode, urlsplit
from uuid import UUID, uuid4

from portfolio_analyst.types import BlackLittermanView
from pydantic import BaseModel, ConfigDict, Field, field_validator

RETURN_VIEW_FIELDS = [
    "symbol",
    "name",
    "current_weight_pct",
    "expected_return_pct",
    "confidence_pct",
    "rationale",
    "source_url",
    "as_of_date",
]
REQUIRED_RETURN_VIEW_FIELDS = {"symbol", "expected_return_pct", "confidence_pct"}
MAX_RETURN_VIEW_ROWS = 250
MAX_RETURN_VIEW_VIEWS = 100
MAX_RETURN_VIEW_CSV_BYTES = 1024 * 1024
DEFAULT_CONFIDENCE_PCT = 60.0
HANDOFF_LIFETIME = timedelta(hours=2)
HANDOFF_ROOT = Path(tempfile.gettempdir()) / "portfolio-analyst" / "return-view-handoffs"


class ReturnViewImportResult(BaseModel):
    row_count: int
    view_count: int
    views: list[BlackLittermanView]
    warnings: list[str] = Field(default_factory=list)


class ReturnViewHandoffRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    views: list[BlackLittermanView] = Field(default_factory=list, max_length=100)
    browser_origin: str = Field(min_length=1, max_length=200)

    @field_validator("views")
    @classmethod
    def validate_unique_symbols(
        cls,
        value: list[BlackLittermanView],
    ) -> list[BlackLittermanView]:
        symbols = [view.symbol for view in value]
        if len(symbols) != len(set(symbols)):
            raise ValueError("Return-view symbols must be unique")
        return value


class ReturnViewHandoffCreateResult(BaseModel):
    handoff_id: str
    status: Literal["pending"]
    codex_url: str
    expires_at: datetime
    row_count: int
    view_count: int


class ReturnViewHandoffStatus(BaseModel):
    handoff_id: str
    status: Literal["pending", "completed"]
    expires_at: datetime
    row_count: int
    view_count: int
    views: list[BlackLittermanView] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    detail: str


class HandoffNotFoundError(ValueError):
    pass


class HandoffExpiredError(ValueError):
    pass


class HandoffAuthorizationError(ValueError):
    pass


class HandoffConflictError(ValueError):
    pass


def _spreadsheet_safe(value: str) -> str:
    stripped = value.lstrip()
    if stripped.startswith(("=", "+", "-", "@")):
        return f"'{value}"
    return value


def _normalize_symbol(value: str) -> str:
    normalized = value.strip()
    if normalized.startswith("'") and normalized[1:].lstrip().startswith(("=", "+", "-", "@")):
        normalized = normalized[1:]
    return normalized.upper()


def _format_percentage(value: float) -> str:
    return f"{value:.6f}".rstrip("0").rstrip(".")


def build_return_view_csv(
    *,
    symbols: list[str],
    names: dict[str, str],
    current_weights: list[float],
    views: list[BlackLittermanView],
) -> str:
    if len(symbols) != len(current_weights):
        raise ValueError("Return-view export symbols and weights must align")
    if len(symbols) > MAX_RETURN_VIEW_ROWS:
        raise ValueError(f"Return-view CSV accepts at most {MAX_RETURN_VIEW_ROWS} modeled assets")
    view_by_symbol = {view.symbol: view for view in views}
    unknown = sorted(set(view_by_symbol) - set(symbols))
    if unknown:
        raise ValueError(
            "Return-view export contains symbols outside the modeled universe: "
            + ", ".join(unknown)
        )

    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=RETURN_VIEW_FIELDS, lineterminator="\n")
    writer.writeheader()
    for index, symbol in enumerate(symbols):
        view = view_by_symbol.get(symbol)
        writer.writerow(
            {
                "symbol": _spreadsheet_safe(symbol),
                "name": _spreadsheet_safe(names.get(symbol, "Modeled holding")),
                "current_weight_pct": _format_percentage(current_weights[index] * 100),
                "expected_return_pct": (
                    _format_percentage(view.expected_return * 100) if view else ""
                ),
                "confidence_pct": (_format_percentage(view.confidence * 100) if view else ""),
                "rationale": "",
                "source_url": "",
                "as_of_date": "",
            }
        )
    return output.getvalue()


def _parse_percentage(
    raw: str,
    *,
    row_number: int,
    label: str,
    minimum: float,
    maximum: float,
) -> float:
    try:
        value = float(raw)
    except ValueError as exc:
        raise ValueError(f"Row {row_number} {label} must be a number") from exc
    if not math.isfinite(value):
        raise ValueError(f"Row {row_number} {label} must be finite")
    if value < minimum or value > maximum:
        raise ValueError(f"Row {row_number} {label} must be between {minimum:g}% and {maximum:g}%")
    return value


def parse_return_view_csv(
    content: str,
    *,
    allowed_symbols: list[str],
) -> ReturnViewImportResult:
    reader = csv.DictReader(io.StringIO(content))
    if reader.fieldnames is None:
        raise ValueError("Return-view CSV must include a header row")
    normalized_fields = [field.strip().lower() for field in reader.fieldnames]
    if len(normalized_fields) != len(set(normalized_fields)):
        raise ValueError("Return-view CSV headers must be unique")
    missing = sorted(REQUIRED_RETURN_VIEW_FIELDS - set(normalized_fields))
    if missing:
        raise ValueError("Return-view CSV is missing required columns: " + ", ".join(missing))
    reader.fieldnames = normalized_fields

    allowed = set(allowed_symbols)
    seen: set[str] = set()
    views: list[BlackLittermanView] = []
    warnings: list[str] = []
    row_count = 0
    for row_number, row in enumerate(reader, start=2):
        if None in row:
            raise ValueError(f"Row {row_number} has more values than the header")
        if not any((value or "").strip() for value in row.values()):
            continue
        row_count += 1
        if row_count > MAX_RETURN_VIEW_ROWS:
            raise ValueError(f"Return-view CSV accepts at most {MAX_RETURN_VIEW_ROWS} data rows")
        symbol = _normalize_symbol(row.get("symbol") or "")
        if not symbol:
            raise ValueError(f"Row {row_number} symbol is required")
        if symbol in seen:
            raise ValueError(f"Row {row_number} duplicates symbol {symbol}")
        if symbol not in allowed:
            raise ValueError(f"Row {row_number} symbol {symbol} is not in the modeled universe")
        seen.add(symbol)

        expected_raw = (row.get("expected_return_pct") or "").strip()
        confidence_raw = (row.get("confidence_pct") or "").strip()
        if not expected_raw:
            if confidence_raw:
                warnings.append(
                    f"{symbol}: confidence was ignored because expected return is blank"
                )
            continue
        expected_pct = _parse_percentage(
            expected_raw,
            row_number=row_number,
            label="expected_return_pct",
            minimum=-100,
            maximum=300,
        )
        confidence_pct = (
            _parse_percentage(
                confidence_raw,
                row_number=row_number,
                label="confidence_pct",
                minimum=1,
                maximum=99,
            )
            if confidence_raw
            else DEFAULT_CONFIDENCE_PCT
        )
        views.append(
            BlackLittermanView(
                symbol=symbol,
                expected_return=expected_pct / 100,
                confidence=confidence_pct / 100,
            )
        )
        if len(views) > MAX_RETURN_VIEW_VIEWS:
            raise ValueError(
                f"Return-view CSV accepts at most {MAX_RETURN_VIEW_VIEWS} direct views"
            )

    if row_count == 0:
        raise ValueError("Return-view CSV contains no data rows")
    return ReturnViewImportResult(
        row_count=row_count,
        view_count=len(views),
        views=views,
        warnings=warnings,
    )


def validate_loopback_origin(value: str) -> str:
    parsed = urlsplit(value.strip())
    if parsed.scheme != "http":
        raise ValueError("Codex handoff requires an http loopback browser origin")
    if parsed.username or parsed.password:
        raise ValueError("Codex handoff browser origin cannot contain credentials")
    if parsed.hostname not in {"127.0.0.1", "localhost"}:
        raise ValueError("Codex handoff browser origin must use 127.0.0.1 or localhost")
    if parsed.path not in {"", "/"} or parsed.query or parsed.fragment:
        raise ValueError("Codex handoff browser origin cannot contain a path, query, or fragment")
    try:
        port = parsed.port
    except ValueError as exc:
        raise ValueError("Codex handoff browser origin has an invalid port") from exc
    authority = parsed.hostname
    if port is not None:
        authority = f"{authority}:{port}"
    return f"http://{authority}"


def build_codex_prompt(
    *,
    browser_origin: str,
    portfolio_id: str,
    handoff_id: str,
    token: str,
) -> str:
    completion_url = (
        f"{browser_origin}/api/portfolios/{portfolio_id}/black-litterman/"
        f"handoffs/{handoff_id}/complete"
    )
    return f"""Help the investor prepare Black-Litterman absolute annual return views.

The current working directory contains return-views.csv with every historically modeled asset.
Work with the investor before changing assumptions. Do not invent expected returns, fill every
asset by default, or present the result as research, advice, or a recommendation.

CSV rules:
- Edit expected_return_pct and confidence_pct only after the investor supplies a view or approves
  a documented method.
- Blank expected_return_pct means no direct view and is valid.
- expected_return_pct must be between -100 and 300.
- confidence_pct must be between 1 and 99; use 60 only when the investor wants the default.
- rationale, source_url, and as_of_date are optional notes and do not enter the model.
- Preserve each symbol exactly once and do not add assets.

When the investor approves the completed worksheet, save return-views.csv and run exactly:

curl --fail --silent --show-error -X POST \\
  {completion_url} \\
  -H 'X-Return-View-Handoff-Token: {token}' \\
  -F 'file=@return-views.csv'

After that request succeeds, use Codex's Browser tool to open {browser_origin}. Find the existing
Portfolio Analyst window, choose Rebalance, keep Risk targets selected, and choose Maximum Sharpe.
Confirm that the page says "Codex draft ready". Do not click Apply; the investor must review and
apply the draft. If Browser is unavailable, tell the investor to return to the original browser
tab, which is already waiting for the completed file."""


class ReturnViewHandoffStore:
    def __init__(
        self,
        root: Path = HANDOFF_ROOT,
        *,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self.root = root
        self.clock = clock
        self._lock = threading.Lock()

    def create(
        self,
        *,
        portfolio_id: str,
        browser_origin: str,
        symbols: list[str],
        names: dict[str, str],
        current_weights: list[float],
        views: list[BlackLittermanView],
    ) -> ReturnViewHandoffCreateResult:
        origin = validate_loopback_origin(browser_origin)
        content = build_return_view_csv(
            symbols=symbols,
            names=names,
            current_weights=current_weights,
            views=views,
        )
        now = self.clock()
        expires_at = now + HANDOFF_LIFETIME
        handoff_id = str(uuid4())
        token = secrets.token_urlsafe(32)
        handoff_dir = self._handoff_dir(handoff_id)
        staging_dir = self.root / f".tmp-{handoff_id}"
        metadata = {
            "handoff_id": handoff_id,
            "portfolio_id": portfolio_id,
            "status": "pending",
            "created_at": now.isoformat(),
            "expires_at": expires_at.isoformat(),
            "token_digest": hashlib.sha256(token.encode()).hexdigest(),
            "allowed_symbols": symbols,
            "row_count": len(symbols),
            "view_count": len(views),
            "warnings": [],
        }
        with self._lock:
            self._cleanup_expired(now)
            self.root.mkdir(parents=True, exist_ok=True, mode=0o700)
            self.root.chmod(0o700)
            try:
                staging_dir.mkdir(mode=0o700)
                self._write_private_text(staging_dir / "return-views.csv", content)
                self._write_metadata(staging_dir, metadata)
                os.replace(staging_dir, handoff_dir)
            except Exception:
                shutil.rmtree(staging_dir, ignore_errors=True)
                raise
        prompt = build_codex_prompt(
            browser_origin=origin,
            portfolio_id=portfolio_id,
            handoff_id=handoff_id,
            token=token,
        )
        codex_url = "codex://threads/new?" + urlencode({"path": str(handoff_dir), "prompt": prompt})
        return ReturnViewHandoffCreateResult(
            handoff_id=handoff_id,
            status="pending",
            codex_url=codex_url,
            expires_at=expires_at,
            row_count=len(symbols),
            view_count=len(views),
        )

    def cleanup_expired(self) -> None:
        """Remove expired, malformed, and abandoned private handoff artifacts."""

        with self._lock:
            self._cleanup_expired(self.clock())

    def status(self, *, portfolio_id: str, handoff_id: str) -> ReturnViewHandoffStatus:
        with self._lock:
            metadata, handoff_dir = self._load_active(portfolio_id, handoff_id)
            if metadata["status"] == "completed":
                content = (handoff_dir / "completed-return-views.csv").read_text(encoding="utf-8")
                parsed = parse_return_view_csv(
                    content,
                    allowed_symbols=metadata["allowed_symbols"],
                )
                return ReturnViewHandoffStatus(
                    handoff_id=handoff_id,
                    status="completed",
                    expires_at=datetime.fromisoformat(metadata["expires_at"]),
                    row_count=parsed.row_count,
                    view_count=parsed.view_count,
                    views=parsed.views,
                    warnings=parsed.warnings,
                    detail="Codex draft ready for investor review.",
                )
            return ReturnViewHandoffStatus(
                handoff_id=handoff_id,
                status="pending",
                expires_at=datetime.fromisoformat(metadata["expires_at"]),
                row_count=metadata["row_count"],
                view_count=metadata["view_count"],
                detail="Waiting for Codex to submit a completed return-view CSV.",
            )

    def complete(
        self,
        *,
        portfolio_id: str,
        handoff_id: str,
        token: str,
        content: str,
    ) -> ReturnViewHandoffStatus:
        with self._lock:
            metadata, handoff_dir = self._load_active(portfolio_id, handoff_id)
            supplied_digest = hashlib.sha256(token.encode()).hexdigest()
            if not secrets.compare_digest(supplied_digest, metadata["token_digest"]):
                raise HandoffAuthorizationError("Return-view handoff token is invalid")
            if metadata["status"] != "pending":
                raise HandoffConflictError("Return-view handoff is already completed")
            parsed = parse_return_view_csv(
                content,
                allowed_symbols=metadata["allowed_symbols"],
            )
            self._write_private_text(
                handoff_dir / "completed-return-views.csv",
                content,
            )
            metadata.update(
                {
                    "status": "completed",
                    "row_count": parsed.row_count,
                    "view_count": parsed.view_count,
                    "warnings": parsed.warnings,
                }
            )
            self._write_metadata(handoff_dir, metadata)
            return ReturnViewHandoffStatus(
                handoff_id=handoff_id,
                status="completed",
                expires_at=datetime.fromisoformat(metadata["expires_at"]),
                row_count=parsed.row_count,
                view_count=parsed.view_count,
                views=parsed.views,
                warnings=parsed.warnings,
                detail="Codex draft ready for investor review.",
            )

    def _handoff_dir(self, handoff_id: str) -> Path:
        try:
            normalized = str(UUID(handoff_id))
        except ValueError as exc:
            raise HandoffNotFoundError("Return-view handoff was not found") from exc
        return self.root / normalized

    def _load_active(self, portfolio_id: str, handoff_id: str) -> tuple[dict, Path]:
        handoff_dir = self._handoff_dir(handoff_id)
        metadata_path = handoff_dir / "metadata.json"
        if (
            not handoff_dir.is_dir()
            or handoff_dir.is_symlink()
            or not metadata_path.is_file()
            or metadata_path.is_symlink()
        ):
            raise HandoffNotFoundError("Return-view handoff was not found")
        try:
            metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
            expires_at = datetime.fromisoformat(metadata["expires_at"])
            allowed_symbols = metadata["allowed_symbols"]
            if not isinstance(allowed_symbols, list) or not all(
                isinstance(symbol, str) for symbol in allowed_symbols
            ):
                raise ValueError("Invalid allowed-symbol metadata")
        except (OSError, TypeError, ValueError, KeyError, json.JSONDecodeError) as exc:
            shutil.rmtree(handoff_dir, ignore_errors=True)
            raise HandoffNotFoundError("Return-view handoff was not found") from exc
        if metadata.get("portfolio_id") != portfolio_id:
            raise HandoffNotFoundError("Return-view handoff was not found")
        if expires_at <= self.clock():
            shutil.rmtree(handoff_dir)
            raise HandoffExpiredError("Return-view handoff expired; create a new one")
        return metadata, handoff_dir

    def _cleanup_expired(self, now: datetime) -> None:
        if not self.root.is_dir():
            return
        for child in self.root.iterdir():
            if not child.is_dir() or child.is_symlink():
                continue
            if child.name.startswith(".tmp-"):
                try:
                    modified_at = datetime.fromtimestamp(child.stat().st_mtime, tz=UTC)
                except OSError:
                    continue
                if modified_at + HANDOFF_LIFETIME <= now:
                    shutil.rmtree(child, ignore_errors=True)
                continue
            try:
                UUID(child.name)
            except ValueError:
                continue
            metadata_path = child / "metadata.json"
            try:
                if metadata_path.is_symlink():
                    raise ValueError("Metadata cannot be a symbolic link")
                metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
                expires_at = datetime.fromisoformat(metadata["expires_at"])
            except (OSError, TypeError, ValueError, KeyError, json.JSONDecodeError):
                shutil.rmtree(child, ignore_errors=True)
                continue
            if expires_at <= now:
                shutil.rmtree(child, ignore_errors=True)

    def _write_metadata(self, handoff_dir: Path, metadata: dict) -> None:
        self._write_private_text(
            handoff_dir / "metadata.json",
            json.dumps(metadata, sort_keys=True),
        )

    @staticmethod
    def _write_private_text(path: Path, content: str) -> None:
        temporary_path = path.with_name(f".{path.name}.{uuid4()}.tmp")
        try:
            descriptor = os.open(
                temporary_path,
                os.O_WRONLY | os.O_CREAT | os.O_EXCL,
                0o600,
            )
            with os.fdopen(descriptor, "w", encoding="utf-8", newline="") as handle:
                handle.write(content)
            temporary_path.chmod(0o600)
            os.replace(temporary_path, path)
            path.chmod(0o600)
        finally:
            temporary_path.unlink(missing_ok=True)
