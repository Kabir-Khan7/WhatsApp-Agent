import base64
import csv
import io
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any
from app.mis.client import MisApiResult


@dataclass
class FormattedReply:
    mode: str                 # "inline" | "evidence" | "empty" | "error"
    summary_text: str
    row_count: int
    filename: str | None = None
    csv_base64: str | None = None
    mimetype: str = "text/csv"


def _format_row_compact(row: dict[str, Any]) -> str:
    pairs = [f"{k}: {v}" for k, v in row.items()]
    return " | ".join(pairs)


def _rows_to_csv_base64(rows: list[dict[str, Any]]) -> str:
    headers: list[str] = []
    seen: set[str] = set()
    for row in rows:
        for k in row.keys():
            if k not in seen:
                seen.add(k)
                headers.append(k)

    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=headers, extrasaction="ignore")
    writer.writeheader()
    writer.writerows(rows)
    return base64.b64encode(buf.getvalue().encode("utf-8")).decode("ascii")


def format_mis_result(
    result: MisApiResult,
    params: dict[str, Any],
    inline_max_rows: int = 10,
) -> FormattedReply:
    if not result.ok:
        return FormattedReply(
            mode="error",
            summary_text=(
                f"Could not fetch *{result.endpoint_name}* right now "
                f"(reason: `{result.error}`). Please try again shortly."
            ),
            row_count=0,
        )

    rows = result.rows
    count = len(rows)
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    tag = " *(mock data)*" if result.is_mock else ""
    params_text = ", ".join(f"{k}={v}" for k, v in params.items()) or "none"

    if count == 0:
        return FormattedReply(
            mode="empty",
            summary_text=(
                f"*{result.endpoint_name}*{tag}\n"
                f"Filters: {params_text}\n"
                f"No matching records found. ({ts})"
            ),
            row_count=0,
        )

    # Short result -> inline text summary
    if count <= inline_max_rows:
        lines = [
            f"*{result.endpoint_name}*{tag} ({count} row{'s' if count != 1 else ''})",
            f"Filters: {params_text}",
            "",
        ]
        for idx, row in enumerate(rows, start=1):
            lines.append(f"{idx}. {_format_row_compact(row)}")
        lines.append(f"\n_Fetched {ts}_")
        return FormattedReply(
            mode="inline",
            summary_text="\n".join(lines),
            row_count=count,
        )

    # Large result -> concise text summary + CSV evidence attachment
    preview = [f"{idx}. {_format_row_compact(row)}" for idx, row in enumerate(rows[:3], start=1)]
    safe_name = result.endpoint_name.replace(" ", "_")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    filename = f"{safe_name}_{stamp}.csv"

    summary = (
        f"*{result.endpoint_name}*{tag} — *{count} rows* returned\n"
        f"Filters: {params_text}\n\n"
        f"Preview (first 3 rows):\n"
        + "\n".join(preview)
        + f"\n\nFull supporting data ({count} rows) is attached as `{filename}`.\n"
        f"_Fetched {ts}_"
    )
    return FormattedReply(
        mode="evidence",
        summary_text=summary,
        row_count=count,
        filename=filename,
        csv_base64=_rows_to_csv_base64(rows),
    )
