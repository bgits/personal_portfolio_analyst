import hashlib
import json

from portfolio_analyst.types import DailyReturnSeries


def passive_replica_input_fingerprint(
    series: DailyReturnSeries,
    catalog_version: str,
) -> str:
    payload = {
        "catalog_version": catalog_version,
        "evidence_status": series.evidence_status,
        "start_date": series.start_date.isoformat() if series.start_date else None,
        "end_date": series.end_date.isoformat() if series.end_date else None,
        "points": [
            {
                "date": point.valuation_date.isoformat(),
                "daily_return": point.daily_return,
                "evidence_status": point.evidence_status,
            }
            for point in series.points
        ],
    }
    encoded = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()
