#!/usr/bin/env python3
"""Export a compressed standalone report or a lean, editable handoff ZIP."""

from __future__ import annotations

import argparse
import base64
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from html import unescape
from html.parser import HTMLParser
import io
import json
import mimetypes
import os
from pathlib import Path, PurePosixPath
import re
import sys
from tempfile import NamedTemporaryFile
from urllib.parse import unquote, urlsplit
from zipfile import ZIP_DEFLATED, ZipFile


ASSET = r"(?:\./)?(?:images|assets)/"
ASSET_REF = re.compile(
    r"""(?P<quote>["'])(?P<quoted>""" + ASSET + r"""[^"'<>\r\n]+)(?P=quote)"""
    r"""|url\(\s*(?P<css>""" + ASSET + r"""[^\s)'"]+)\s*\)"""
)
IMAGE_TYPES = {".jpg", ".jpeg", ".png", ".webp", ".avif", ".bmp", ".gif", ".tiff", ".tif"}
VIDEO_TYPES = {".mp4",".m4v",".webm",".mov"}
SOURCE_TYPES = IMAGE_TYPES | VIDEO_TYPES | {".svg", ".ai", ".psd", ".pdf", ".dwg", ".xlsx", ".xls", ".xlsm", ".csv", ".tsv"}
TABLE_TYPES = {".xlsx", ".xls", ".xlsm", ".csv", ".tsv"}
SUFFIX = r"\.(?:" + "|".join(sorted(s[1:] for s in SOURCE_TYPES)) + r")"
EMBEDDED_RASTER = re.compile(r"data:image/(?:png|jpe?g|webp);base64,([A-Za-z0-9+/=]+)")
LINK = re.compile(r"(?P<open>!?\[[^\]\n]*\]\()(?P<target><[^>\n]+>|[^)\n]+)\)")
LOGO = re.compile(r"""(?m)^(logo:[ \t]*)(["']?)([^'"\r\n]+)\2$""")
BARE_SOURCE = re.compile(
    r"^(?P<prefix>[ \t]*(?:(?:[-*][ \t]+)?"
    r"(?:图片|原图|图纸|底图|指标|正文|表格|资料)[^：:\n]*[：:][ \t]*)?)"
    r"(?P<target>(?![!<\[#>*])[^<>\[\]\n]*?" + SUFFIX + r")(?=[ \t]*$|[ \t]+)",
    re.M | re.I,
)
DRIVE_PATH = re.compile(r"^[a-z]:[\\/]", re.I)
MEDIA_INITIALIZER = re.compile(r'<link\b(?=[^>]*\brel=["\']modulepreload["\'])(?=[^>]*\bhref=["\'](?:\./)?assets/motion\.min\.js["\'])[^>]*>\s*', re.I)
STATE_KIND = re.compile(r'(<(?:template|script)\b[^>]*\bid="report-saved-text"[^>]*\bdata-file-kind=")source(")', re.I)
WEB_DIR = "可编辑网页"
DEFAULT_LAUNCHER = (
    '<!doctype html><meta charset="utf-8"><meta http-equiv="refresh" '
    'content="0;url=index.html?mode=edit"><title>编辑模式</title>'
    '<a href="index.html?mode=edit">进入编辑工作台</a>'
).encode()


class Deck(HTMLParser):
    """Read slide identities without parsing template slides outside the deck."""

    VOID = set("area base br col embed hr img input link meta param source track wbr".split())

    def __init__(self, markup: str):
        super().__init__(convert_charrefs=True)
        self.depth = None
        self.pages = []
        self.feed(markup)
        if not self.pages:
            raise ValueError("找不到 #deck 中的汇报页面，请选择现稿网页目录。")

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if attrs.get("id") == "deck":
            self.depth = 0
        elif self.depth is not None:
            if self.depth == 0 and tag == "section":
                self.pages.append((attrs.get("data-page-id"), attrs.get("aria-label"), attrs.get("data-layout")))
            if tag not in self.VOID:
                self.depth += 1

    def handle_startendtag(self, tag, attrs):
        if tag not in self.VOID:
            self.handle_starttag(tag, attrs)
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        if self.depth is not None:
            self.depth = self.depth - 1 if self.depth else None


def ref_text(match: re.Match) -> str:
    return match["quoted"] or match["css"]


def web_assets(markup: str, site: Path) -> dict[str, Path]:
    refs = {}
    for match in ASSET_REF.finditer(markup):
        ref = ref_text(match)
        path = (site / unquote(urlsplit(unescape(ref)).path)).resolve()
        if not path.is_relative_to(site) or not path.is_file():
            raise ValueError(f"网页资源不存在或不在网页目录内：{ref}")
        refs[ref] = path
    return refs


def media_uri(mime: str, data: bytes) -> str:
    return f"data:{mime};base64,{base64.b64encode(data).decode('ascii')}"


def standalone(markup: str, refs: dict[str, Path], edge: int, quality: int) -> str:
    try:
        from PIL import Image, ImageOps
    except ImportError as exc:
        raise ValueError("压缩外发版需要 Pillow，可运行 python -m pip install Pillow 安装。") from exc

    def raster(payload: bytes) -> str:
        with Image.open(io.BytesIO(payload)) as opened:
            if getattr(opened, "is_animated", False):
                mime = Image.MIME.get(opened.format, "application/octet-stream")
                return media_uri(mime, payload)
            image = ImageOps.exif_transpose(opened)
            if image.mode not in {"RGB", "RGBA"} or "transparency" in image.info:
                image = image.convert("RGBA" if "transparency" in image.info else "RGB")
            image.thumbnail((edge, edge), Image.Resampling.LANCZOS)
            result = io.BytesIO()
            image.save(result, "WEBP", quality=quality, method=3, exact=True)
            return media_uri("image/webp", result.getvalue())

    def encode(path: Path) -> str:
        payload = path.read_bytes()
        suffix = path.suffix.lower()
        if suffix in IMAGE_TYPES:
            return raster(payload)
        if suffix == ".svg":
            text = EMBEDDED_RASTER.sub(lambda m: raster(base64.b64decode(m[1])), payload.decode("utf-8"))
            return media_uri("image/svg+xml", text.encode("utf-8"))
        mime = "text/javascript" if suffix in {".js", ".mjs"} else mimetypes.guess_type(path.name)[0]
        if not mime:
            raise ValueError(f"未识别的网页资源类型：{path.name}")
        return media_uri(mime, payload)

    markup = MEDIA_INITIALIZER.sub("", markup)
    paths = sorted(set(refs.values()))
    with ThreadPoolExecutor(max_workers=4) as workers:
        encoded = dict(zip(paths, workers.map(encode, paths), strict=True))

    def substitute(match: re.Match) -> str:
        uri = encoded[refs[ref_text(match)]]
        if match["quote"]:
            return f'{match["quote"]}{uri}{match["quote"]}'
        return f'url("{uri}")'

    result = STATE_KIND.sub(r"\g<1>standalone\g<2>", ASSET_REF.sub(substitute, markup), count=1)
    if ASSET_REF.search(result) or Deck(result).pages != Deck(markup).pages:
        raise ValueError("生成的外发文件未通过资源或页面校验。")
    return result


def hash_file(path: Path) -> bytes:
    digest = sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            digest.update(block)
    return digest.digest()


def portable_outline(outline: Path, project_root: Path, members: dict[str, Path],
                     extra: list[Path]) -> str:
    assets_by_size = {}
    for path in members.values():
        if path.suffix.lower() in IMAGE_TYPES | {".svg"}:
            assets_by_size.setdefault(path.stat().st_size, []).append(path)
    by_source = {path: name for name, path in members.items()}
    fingerprints = {}

    def digest(path: Path) -> bytes:
        if path not in fingerprints:
            fingerprints[path] = hash_file(path)
        return fingerprints[path]

    def add_source(path: Path) -> str:
        path = path.resolve()
        if not path.is_relative_to(project_root) or not path.is_file():
            raise ValueError(f"找不到大纲引用，或路径超出 --project-root：{path}")
        if path in by_source:
            return by_source[path]
        if path.suffix.lower() in IMAGE_TYPES | {".svg"}:
            for candidate in assets_by_size.get(path.stat().st_size, []):
                if digest(path) == digest(candidate):
                    by_source[path] = by_source[candidate]
                    return by_source[path]
        folder = "表格" if path.suffix.lower() in TABLE_TYPES else "视频" if path.suffix.lower() in VIDEO_TYPES else "图件"
        relative = PurePosixPath("原始资料", folder, path.name).as_posix()
        if relative in members:
            relative = PurePosixPath("原始资料", folder, f"{path.stem}-{digest(path).hex()[:10]}{path.suffix}").as_posix()
            if relative in members and digest(path) != digest(members[relative]):
                raise ValueError(f"交接文件重名：{path}")
        members[relative] = path
        by_source[path] = relative
        return relative

    def rewrite(target: str) -> str:
        target = target.strip()
        if not target or target.startswith("#") or (urlsplit(target).scheme and not DRIVE_PATH.match(target)):
            return target
        file, delimiter, fragment = target.partition("#")
        local = Path(unquote(file).replace("\\", "/"))
        if local.suffix.lower() not in SOURCE_TYPES:
            return target
        return add_source(outline.parent / local) + delimiter + fragment

    def link(match: re.Match) -> str:
        value = match["target"]
        angle = value.startswith("<") and value.endswith(">")
        target = value[1:-1] if angle else value
        new = rewrite(target)
        if new == target:
            return match[0]
        if angle or " " in new or "(" in new:
            new = f"<{new}>"
        return match["open"] + new + ")"

    # The handoff outline excludes hidden historical blocks. Interactive assets still
    # referenced by the live report are already in members and are always retained.
    text = re.sub(r"<!--.*?-->", "", outline.read_text(encoding="utf-8-sig"), flags=re.S)
    text = LOGO.sub(lambda m: m[1] + '"' + rewrite(m[3]) + '"', text)
    text = BARE_SOURCE.sub(lambda m: m["prefix"] + rewrite(m["target"]), text)
    text = LINK.sub(link, text)
    added = [add_source(path) for path in extra]
    if added:
        source_links = "\n".join(f"- [{PurePosixPath(name).name}](<{name}>)" for name in dict.fromkeys(added))
        text = text.rstrip() + "\n\n## 交接补充源文件\n\n" + source_links + "\n"
    return text.rstrip() + "\n"


def handoff_guide(slides: int, external_name: str, checker: bool) -> str:
    check = (' 若修改了脚本，在交接目录运行 '
             'node --experimental-vm-modules "可编辑网页/tools/check_inline_scripts.mjs"。') if checker else ""
    return f"""# 汇报交接与 AI 修改说明

解压后，用 Chrome 或 Edge 打开「可编辑网页/编辑模式.html」。进入文案编辑后点「保存到文件」，选择解压目录下的「可编辑网页/index.html」。也可使用编辑器的下载功能，在同一目录替换 index.html。单文件「{external_name}」用于浏览和汇报。

- 现稿有 {slides} 页。以「可编辑网页/index.html」中 #deck 的页面顺序为准。
- 给 AI 的修改任务从「汇报大纲.md」和现稿入手。按 data-page-id、data-edit-id 定位目标，改动限于本轮范围。检查头部 report-saved-text 中同 ID 的已保存覆盖项，保留其他人的文案修改。
- 增删、改序、拆分或合并后同步整份大纲中的页码和引用。交接版路径已改写，首次核对后重新记录页面标识与大纲基线。
- 保留目录与页码绑定、模板库、排版属性、图片放大、比较交互、动画和编辑脚本。换图片时使用相对路径，同步对应的放大图和大纲引用。
- 表格和摘要按同一份有效源表复核，同步受影响的小计和总计。逐字节相同的原图与网页资源共用一份，可通过大纲链接找到。
- 用浏览器复查修改页、相邻页、目录跳转和编辑模式。涉及交互和排版时查看桌面与手机效果。{check}

在交接目录执行下面的命令重新生成单文件外发版。此命令需要 Python 3.10 及以上和 Pillow。

~~~powershell
python "可编辑网页/tools/package_report.py" export --site "可编辑网页" --output "更新后的汇报-外发压缩版.html"
~~~
"""


def create_zip(path: Path, members: dict[str, Path], generated: dict[str, bytes], root: str) -> None:
    with ZipFile(path, "w", ZIP_DEFLATED, compresslevel=3) as archive:
        for name, file in sorted(members.items()):
            archive.write(file, f"{root}/{name}")
        for name, data in sorted(generated.items()):
            archive.writestr(f"{root}/{name}", data)
    with ZipFile(path) as archive:
        names = set(archive.namelist())
        if len(names) != len(members) + len(generated) or archive.testzip() is not None:
            raise ValueError("ZIP 完整性校验未通过。")


def arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    export = modes.add_parser("export", help="生成单文件压缩外发 HTML")
    pack = modes.add_parser("pack", help="生成可移植的精简交接 ZIP")
    for mode in (export, pack):
        mode.add_argument("--site", required=True, type=Path, help="含最新版 index.html 的可编辑网页目录")
        mode.add_argument("--output", required=True, type=Path)
        mode.add_argument("--max-edge", type=int, default=3200, help="外发版图片最长边，默认 3200")
        mode.add_argument("--quality", type=int, default=91, help="外发版 WebP 质量，默认 91")
    pack.add_argument("--outline", required=True, type=Path)
    pack.add_argument("--project-root", type=Path, help="允许引用的项目根目录，默认大纲所在目录")
    pack.add_argument("--source", action="append", type=Path, default=[], help="额外的现稿源文件，可重复")
    pack.add_argument("--dry-run", action="store_true", help="只核对输入和打包范围")
    return parser.parse_args()


def main() -> None:
    args = arguments()
    site = args.site.resolve(strict=True)
    index = site / "index.html"
    output = args.output.resolve()
    suffix = ".zip" if args.mode == "pack" else ".html"
    if output.suffix.lower() != suffix or args.max_edge <= 0 or not 0 <= args.quality <= 100:
        raise ValueError(f"输出需为 {suffix}，并指定有效的压缩尺寸和质量。")
    if output.exists():
        raise ValueError(f"输出已存在，请为这次交付指定新的文件名：{output}")
    index_data = index.read_bytes()
    source = index_data.decode("utf-8-sig")
    page_count = len(Deck(source).pages)
    refs = web_assets(source, site)
    members = {}
    generated = {}
    warnings = []
    if args.mode == "pack":
        outline = args.outline.resolve(strict=True)
        root = (args.project_root or outline.parent).resolve(strict=True)
        members = {f"{WEB_DIR}/{path.relative_to(site).as_posix()}": path for path in set(refs.values())}
        generated[f"{WEB_DIR}/index.html"] = index_data
        launcher = site / "编辑模式.html"
        if launcher.is_file():
            members[f"{WEB_DIR}/{launcher.name}"] = launcher
        else:
            generated[f"{WEB_DIR}/编辑模式.html"] = DEFAULT_LAUNCHER
        checker = site / "tools/check_inline_scripts.mjs"
        if checker.is_file():
            members[f"{WEB_DIR}/tools/{checker.name}"] = checker
        members[f"{WEB_DIR}/tools/package_report.py"] = Path(__file__).resolve()
        text = portable_outline(outline, root, members, args.source)
        declared = re.search(r"(?m)^>.*?(?:共|对应|总页数[：:])\s*(\d+)\s*页", text)
        if '<!-- report-sync-v1' in outline.read_text(encoding='utf-8-sig'):
            from outline_sync import audit, read
            audit_result,_ = audit(site,outline,read(outline),'check')
            if audit_result['errors']:
                raise ValueError('正式大纲未同步。'+str(audit_result['errors']))
            warnings.extend(audit_result['review'])
        sync_helper=Path(__file__).with_name('outline_sync.py')
        if sync_helper.is_file():
            members[f"{WEB_DIR}/tools/outline_sync.py"]=sync_helper
        if declared and int(declared[1]) != page_count:
            raise ValueError(f"大纲标注 {declared[1]} 页，现稿为 {page_count} 页。交付前核对大纲页码。")
        generated["汇报大纲.md"] = text.encode()
        external_name = "汇报-外发压缩版.html"
        generated["AGENTS.md"] = handoff_guide(page_count, external_name, checker.is_file()).encode()
        if args.dry_run:
            print(json.dumps({"pages": page_count, "web_assets": len(set(refs.values())),
                              "source_files": sum(name.startswith("原始资料/") for name in members),
                              "source_videos": sum(name.startswith("原始资料/视频/") for name in members),
                              "zip_files": len(members) + len(generated) + 1, "warnings": warnings}, ensure_ascii=False))
            return

    def signature(path: Path) -> tuple[int, int]:
        stat = path.stat()
        return stat.st_size, stat.st_mtime_ns

    asset_signatures = {path: signature(path) for path in set(refs.values())}
    shared = standalone(source, refs, args.max_edge, args.quality).encode()
    output.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(prefix=".report-delivery-", dir=output.parent, delete=False) as temp:
        pending = Path(temp.name)
    try:
        if args.mode == "pack":
            generated[external_name] = shared
            create_zip(pending, members, generated, output.stem)
        else:
            pending.write_bytes(shared)
        if index.read_bytes() != index_data or any(signature(path) != old for path, old in asset_signatures.items()):
            raise ValueError("生成期间现稿或网页资源有新修改，请用最新版本重试。")
        if output.exists():
            raise ValueError(f"输出已存在：{output}")
        os.replace(pending, output)
    finally:
        pending.unlink(missing_ok=True)
    print(json.dumps({"output": str(output), "pages": page_count, "web_assets": len(set(refs.values())),
                      "mib": round(output.stat().st_size / 1048576, 1), "warnings": warnings}, ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError) as error:
        print(f"交付失败：{error}", file=sys.stderr)
        sys.exit(1)
