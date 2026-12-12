from __future__ import annotations

from datetime import datetime, timezone
from typing import Any


def render(resources: list[dict[str, Any]], changes: list[dict[str, Any]], scan_date: str) -> str:
    by_score = sorted(resources, key=lambda item: item["evaluation"]["score"], reverse=True)
    new_items = [item for item in changes if item["type"] == "new"]
    new_resources = _lookup(new_items, resources)
    warnings = [item for item in resources if item["security"]["status"] in {"critical", "review_required"}]
    inactive = [item for item in resources if item.get("archived") or _inactive(item)]
    lines = [
        "# Báo cáo hệ sinh thái Claude Agent",
        "",
        f"> Cập nhật: {scan_date} · {len(resources)} tài nguyên được theo dõi · Báo cáo tạo tự động",
        "",
        "## 1. Tóm tắt điều hành",
        f"Đợt quét xác minh {len(resources)} tài nguyên; ghi nhận {len(new_items)} phát hiện mới và {len(changes)} thay đổi đáng chú ý. Điểm số là đánh giá heuristic, không thay thế kiểm tra chuyên gia.",
        "",
        "## 2. Tài nguyên mới",
    ]
    lines.extend(_resource_line(item) for item in new_resources)
    if not new_items:
        lines.append("- Không có tài nguyên mới trong đợt này.")
    lines += ["", "## 3. Tài nguyên được đề xuất hàng đầu"]
    lines.extend(_resource_line(item) for item in by_score[:10])
    lines += ["", "## 4. Cập nhật đáng chú ý"]
    lines.extend(f'- {change["name"]}: {change["type"]} {change.get("from", "")} → {change.get("to", change.get("version", "" ) )}' for change in changes[:20])
    if not changes:
        lines.append("- Không phát hiện thay đổi so với dữ liệu trước.")
    ranking_changes = [
        item for item in changes
        if item["type"] in {"score_changed", "security_status_changed"}
    ]
    lines += ["", "## 5. Thay đổi thứ hạng"]
    if ranking_changes:
        lines.extend(
            f'- **{item["name"]}**: {item["type"]} — {item.get("from", "")} → {item.get("to", "")}'
            for item in ranking_changes[:20]
        )
    else:
        lines.append("- Không ghi nhận thay đổi thứ hạng hoặc trạng thái bảo mật đáng chú ý.")
    lines += ["## 6. Cảnh báo bảo mật"]
    lines.extend(f'- **{item["name"]}** ({item["security"]["status"]}, {item["security"]["score"]}/100): {"; ".join(item["security"]["findings"])}' for item in warnings[:20])
    if not warnings:
        lines.append("- Không có cảnh báo theo các kiểm tra metadata giới hạn của đợt này.")
    lines += ["", "## 7. Dự án ngừng hoạt động hoặc lưu trữ"]
    lines.extend(f'- **{item["name"]}** — {"đã lưu trữ" if item.get("archived") else "không có hoạt động gần đây"}; lần đẩy gần nhất: {item.get("pushed_at") or "không rõ"}.' for item in inactive[:20])
    if not inactive:
        lines.append("- Chưa xác định dự án ngừng hoạt động theo ngưỡng 12 tháng.")
    lines += ["", "## 8. Gợi ý tích hợp với Claude", "- Ưu tiên giao thức MCP hoặc Agent Skills có tài liệu rõ ràng; kiểm tra quyền công cụ, phạm vi dữ liệu và lệnh cài đặt trước khi bật.", "- Không tự động cài đặt/chạy công cụ được phát hiện; thử nghiệm trong môi trường cô lập và quyền tối thiểu.", "", "## 9. Liên kết cài đặt và tài liệu chính thức"]
    lines.extend(f'- [{item["name"]}]({item["url"]}) — {item.get("release_url") or item.get("readme_url") or item["url"]}' for item in by_score[:10])
    lines += ["", "## 10. Giới hạn nghiên cứu và câu hỏi chưa giải quyết", "- Tập dữ liệu hiện dựa chủ yếu vào GitHub Search/API và metadata công khai; chưa kiểm tra sâu toàn bộ mã nguồn, phụ thuộc, PR/issue, lịch sử commit hay các registry PyPI/npm/Hugging Face.", "- API GitHub ẩn cảnh báo Dependabot với một số repository/token; trạng thái bảo mật chưa đủ bằng chứng bị giới hạn điểm.", "- README, nội dung repo và đầu ra công cụ bên ngoài được coi là dữ liệu không tin cậy; chưa có phân tích prompt injection tự động đáng tin cậy.", "", "## Phụ lục: thông tin từng tài nguyên"]
    lines.extend(_full_resource(item) for item in by_score)
    return "\n".join(lines).rstrip() + "\n"


def _resource_line(item: dict[str, Any]) -> str:
    ev, sec = item["evaluation"], item["security"]
    return f'- **[{item["name"]}]({item["url"]})** · {item.get("category_id")} · {ev["score"]}/100 ({ev["tier"]}) · bảo mật: {sec["status"]}. {item.get("description") or "Chưa có mô tả."}'


def _full_resource(item: dict[str, Any]) -> str:
    sec = item["security"]
    return "\n".join([
        f'\n### {item["name"]}',
        f'- **Danh mục:** {item.get("category_id")}',
        f'- **URL chính thức:** {item["url"]}',
        f'- **Mô tả:** {item.get("description") or "Chưa có mô tả."}',
        f'- **Phiên bản mới nhất:** {item.get("latest_version") or "Chưa xác định"}',
        f'- **Tương thích:** {item["evaluation"]["criteria"]["compatibility"]}/100 heuristic',
        f'- **Điểm:** {item["evaluation"]["score"]}/100 — {item["evaluation"]["tier"]}; chấm ngày {item["evaluation"]["scored_at"]}',
        f'- **Bảo mật:** {sec["status"]} ({sec["score"]}/100; tin cậy {sec["confidence"]}); {"; ".join(sec["findings"])}',
        f'- **Ưu điểm:** README/tài liệu đã phát hiện; hoạt động và mức phổ biến được ghi nhận.',
        f'- **Hạn chế:** {", ".join(sec["limitations"])}',
        '- **Trường hợp dùng:** Đánh giá làm thành phần agent sau khi xác minh quyền, nguồn gốc và môi trường chạy.',
        f'- **Tài liệu:** {item.get("readme_url") or item["url"]}',
    ])


def _lookup(changes: list[dict[str, Any]], resources: list[dict[str, Any]]) -> list[dict[str, Any]]:
    urls = {change.get("url") for change in changes}
    return [item for item in resources if item["url"] in urls]


def _inactive(item: dict[str, Any]) -> bool:
    pushed = item.get("pushed_at")
    if not pushed:
        return False
    try:
        date = datetime.fromisoformat(pushed.replace("Z", "+00:00"))
        return (datetime.now(timezone.utc) - date).days > 365
    except ValueError:
        return False

