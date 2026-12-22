from __future__ import annotations
import hashlib, html, re, shutil
from pathlib import Path
from typing import Any
from project_model import clean_title
EMPTY_IMAGE = "data:image/gif;base64,R0lGODlhAQABAAAAACw="

def esc(value: Any) -> str:
    return html.escape('' if value is None else str(value), quote=True)


def compact_text(value: str, limit: int = 240) -> str:
    text = re.sub(r"\s+", " ", value or "").strip()
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def split_points(value: str, limit: int = 3) -> list[str]:
    if not value:
        return []
    raw = [item.strip() for item in re.split(r"(?:\r?\n)+|(?<=[。；;])", value) if item.strip()]
    return raw[:limit]


def slug(value: str) -> str:
    base = re.sub(r"[^A-Za-z0-9._-]+", "-", value).strip("-.").lower()
    return base[:48] or "asset"


class AssetCopier:
    def __init__(self, output: Path):
        self.output = output
        self.asset_dir = output / "images" / "project"
        self.asset_dir.mkdir(parents=True, exist_ok=True)
        self.cache: dict[str, str] = {}

    def copy(self, item: dict[str, Any] | None) -> str:
        if not item:
            return EMPTY_IMAGE
        if item.get("remote"):
            return item.get("target") or EMPTY_IMAGE
        resolved = item.get("resolved")
        if not resolved:
            return EMPTY_IMAGE
        source = Path(resolved)
        if not source.is_file():
            return EMPTY_IMAGE
        key = str(source.resolve())
        if key in self.cache:
            return self.cache[key]
        stat = source.stat()
        digest = hashlib.sha1(f"{key}|{stat.st_size}|{stat.st_mtime_ns}".encode("utf-8")).hexdigest()[:8]
        destination = self.asset_dir / f"{slug(source.stem)}-{digest}{source.suffix.lower()}"
        if not destination.exists() or destination.stat().st_size != source.stat().st_size:
            shutil.copy2(source, destination)
        relative = destination.relative_to(self.output).as_posix()
        self.cache[key] = relative
        return relative


def bilingual_heading_label(page: dict[str, Any]) -> tuple[str, str]:
    if page.get("type") == "contents":
        return "汇报结构", "REPORT STRUCTURE"
    if not page.get("chapter") and page.get("title") == "主创介绍":
        return "项目介绍", "PROJECT PROFILE"
    return clean_title(page.get("chapter") or ""), page.get("chapterEn") or ""


def has_body_headings(page: dict[str, Any]) -> bool:
    return page.get("type") != "render" and bool(bilingual_heading_label(page)[0])


def heading_edit_id(page: dict[str, Any], role: str) -> str:
    page_id = page.get("id")
    return f' data-edit-id="{esc(page_id)}-{role}-heading"' if page_id else ""


def page_chrome(page_number: int, total: int, label: str, *, dark: bool = False,
                page: dict[str, Any] | None = None) -> str:
    color = " style=\"color:rgba(255,255,255,.78)\"" if dark else ""
    title = esc(label)
    edit_id = ""
    if page and has_body_headings(page):
        chapter, chapter_en = bilingual_heading_label(page)
        title = f'<span class="report-chapter-zh" lang="zh">{esc(chapter)}</span>'
        if chapter_en:
            title += f'<span lang="en"> / {esc(chapter_en)}</span>'
        edit_id = heading_edit_id(page, "chapter")
    return f'<div class="chrome-min"{color}><div class="l"{edit_id}>{title}</div><div class="r">{page_number:02d} / {total:02d}</div></div>'


def first_image(page: dict[str, Any]) -> dict[str, Any] | None:
    images = page.get("images") or []
    return images[0] if images else None


def _css_length(value: Any, fallback: str) -> str:
    candidate = str(value or "").strip()
    return candidate if re.fullmatch(r"\d+(?:\.\d+)?(?:%|px|vw|vh)", candidate) else fallback

