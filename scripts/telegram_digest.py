#!/usr/bin/env python3
"""Send a concise daily Vietnamese ecosystem digest to a Telegram chat."""
from __future__ import annotations

import html
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
TELEGRAM_API = "https://api.telegram.org"
MAX_MESSAGE_LENGTH = 3900


def build_digest(data_dir: Path = ROOT / "data", report_url: str | None = None) -> str:
    resources = _load(data_dir / "resources.json", [])
    discoveries = _load(data_dir / "discoveries.json", {})
    state = _load(data_dir / "state.json", {})
    if not isinstance(resources, list):
        raise ValueError("data/resources.json must contain a JSON array")

    scores = [
        item.get("evaluation", {}).get("score", 0)
        for item in resources
        if isinstance(item.get("evaluation", {}).get("score", 0), int)
    ]
    critical = [
        item for item in resources
        if item.get("security", {}).get("status") == "critical"
    ]
    review = [
        item for item in resources
        if item.get("security", {}).get("status") == "review_required"
    ]
    new_items = [
        item for item in discoveries.get("changes", [])
        if item.get("type") == "new"
    ]
    top = sorted(
        resources,
        key=lambda item: item.get("evaluation", {}).get("score", 0),
        reverse=True,
    )[:5]

    lines = [
        "<b>🧭 Claude Agent Ecosystem — báo cáo 24 giờ</b>",
        "",
        f"📚 Tài nguyên: <b>{len(resources)}</b> · "
        f"Điểm trung bình: <b>{round(sum(scores) / len(scores)) if scores else 0}/100</b>",
        f"🆕 Phát hiện mới ở lần quét gần nhất: <b>{len(new_items)}</b>",
        f"🛡️ Cảnh báo: <b>{len(critical)} nghiêm trọng</b>, "
        f"<b>{len(review)} cần xem xét</b>",
        f"⏱️ Lần quét thành công gần nhất: "
        f"<code>{html.escape(str(state.get('last_successful_run_at') or 'chưa có'))}</code>",
        "",
        "<b>Top đề xuất hiện tại</b>",
    ]
    if top:
        for index, item in enumerate(top, start=1):
            name = html.escape(str(item.get("name") or "Không tên"))
            score = item.get("evaluation", {}).get("score", 0)
            url = _safe_link(item.get("url"))
            if url:
                lines.append(f'{index}. <a href="{html.escape(url, quote=True)}">{name}</a> — {score}/100')
            else:
                lines.append(f"{index}. {name} — {score}/100")
    else:
        lines.append("Chưa có dữ liệu tài nguyên; báo cáo sẽ cập nhật sau lần quét thành công.")

    if critical or review:
        lines.extend(["", "<b>Cảnh báo bảo mật nổi bật</b>"])
        for item in (critical + review)[:5]:
            name = html.escape(str(item.get("name") or "Không tên"))
            status = html.escape(str(item.get("security", {}).get("status", "unknown")))
            findings = item.get("security", {}).get("findings", [])
            finding = html.escape(str(findings[0])) if findings else "Cần kiểm tra thủ công."
            lines.append(f"⚠️ <b>{name}</b> ({status}): {finding}")

    if report_url:
        lines.extend(["", f'<a href="{html.escape(report_url, quote=True)}">Mở báo cáo chi tiết</a>'])
    message = "\n".join(lines)
    if len(message) > MAX_MESSAGE_LENGTH:
        message = message[: MAX_MESSAGE_LENGTH - 40].rsplit("\n", 1)[0] + "\n…\n<i>Đã rút gọn để phù hợp giới hạn Telegram.</i>"
    return message


def send_message(token: str, chat_id: str, text: str, attempts: int = 3) -> None:
    if not token.strip() or not chat_id.strip():
        raise ValueError("TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID are required")
    endpoint = f"{TELEGRAM_API}/bot{urllib.parse.quote(token, safe=':')}/sendMessage"
    body = json.dumps({
        "chat_id": chat_id,
        "text": text,
        "parse_mode": "HTML",
        "disable_web_page_preview": True,
    }).encode("utf-8")
    request = urllib.request.Request(
        endpoint,
        data=body,
        headers={"Content-Type": "application/json", "User-Agent": "claude-agent-ecosystem/0.1"},
        method="POST",
    )
    for attempt in range(attempts):
        try:
            with urllib.request.urlopen(request, timeout=20) as response:  # nosec B310
                payload = json.loads(response.read().decode("utf-8"))
            if payload.get("ok") is True:
                return
            parameters = payload.get("parameters", {})
            retry_after = parameters.get("retry_after")
            if retry_after is not None and attempt + 1 < attempts:
                time.sleep(min(60, max(0, int(retry_after))))
                continue
            raise RuntimeError(f"Telegram rejected message (error_code={payload.get('error_code', 'unknown')})")
        except urllib.error.HTTPError as error:
            if error.code == 429 and attempt + 1 < attempts:
                retry_after = error.headers.get("Retry-After", "1")
                try:
                    time.sleep(min(60, max(0, int(retry_after))))
                except ValueError:
                    time.sleep(1)
                continue
            raise RuntimeError(f"Telegram request failed with HTTP {error.code}") from None
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as error:
            if attempt + 1 == attempts:
                raise RuntimeError(f"Telegram request failed after {attempts} attempts ({type(error).__name__})") from None
            time.sleep(min(8, 2**attempt))
    raise RuntimeError("Telegram request retries exhausted")


def _load(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


def _safe_link(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    parsed = urllib.parse.urlparse(value)
    if parsed.scheme != "https" or not parsed.netloc:
        return None
    return value


def main() -> int:
    try:
        token = os.environ["TELEGRAM_BOT_TOKEN"]
        chat_id = os.environ["TELEGRAM_CHAT_ID"]
        repository = os.getenv("GITHUB_REPOSITORY", "vukiengiang2025-sys/claude-agent-ecosystem")
        report_url = f"https://github.com/{repository}/blob/main/reports/latest-report.md"
        send_message(token, chat_id, build_digest(report_url=report_url))
        print("Daily Telegram digest sent.")
    except (KeyError, OSError, ValueError, RuntimeError) as error:
        print(f"Telegram digest failed: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
