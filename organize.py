#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
文件分类整理工具（file organizer）

把杂乱、多层嵌套的文件夹按「文件类型」归入分类目录。
默认只预览不动文件；加 --apply 才执行；每次执行都会写日志，可用 --undo 回滚。

用法示例（Windows 用 python，macOS / Linux 用 python3）：
    python organize.py "D:\\下载"                    # 预览
    python3 organize.py "~/Downloads"                # 预览（macOS / Linux）
    python organize.py "D:\\下载" --apply            # 执行（会二次确认）
    python organize.py "D:\\下载" --apply --copy     # 复制而不移动
    python organize.py "D:\\下载" --apply --keep-structure   # 保留原目录层级
    python organize.py "D:\\下载" --apply --date-folder year-month  # 分类下再按年月分
    python organize.py --undo "D:\\下载\\_organize_log_20260101_120000.csv"
    python organize.py --list                        # 查看分类规则

也可以直接用启动脚本：Windows 双击 整理文件.bat，
macOS / Linux 运行 ./organize.sh（macOS 还可双击 整理文件.command）。
"""

from __future__ import annotations

import argparse
import csv
import fnmatch
import hashlib
import os
import re
import shlex
import shutil
import stat as stat_module
import sys
import time
import unicodedata
from dataclasses import dataclass
from pathlib import Path

# ---------------------------------------------------------------- 分类规则

CATEGORY_RULES: list[tuple[str, set[str]]] = [
    ("图片", {
        ".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp", ".tif", ".tiff",
        ".svg", ".ico", ".heic", ".heif", ".avif", ".raw", ".cr2", ".nef",
        ".arw", ".dng", ".psd", ".ai", ".eps", ".xcf",
    }),
    ("视频", {
        ".mp4", ".mkv", ".avi", ".mov", ".wmv", ".flv", ".webm", ".m4v",
        ".mpg", ".mpeg", ".ts", ".m2ts", ".3gp", ".rmvb", ".rm", ".vob",
    }),
    ("音频", {
        ".mp3", ".wav", ".flac", ".aac", ".ogg", ".oga", ".m4a", ".wma",
        ".ape", ".opus", ".mid", ".midi", ".aiff", ".amr",
    }),
    ("文档", {
        ".doc", ".docx", ".txt", ".md", ".markdown", ".rtf", ".odt", ".wps",
        ".tex", ".log", ".pages", ".epub", ".mobi", ".azw", ".azw3",
        ".djvu", ".chm", ".pdf",
    }),
    ("表格", {".xls", ".xlsx", ".xlsm", ".xlsb", ".csv", ".tsv", ".ods", ".et"}),
    ("演示文稿", {".ppt", ".pptx", ".pps", ".ppsx", ".odp", ".key", ".dps"}),
    ("压缩包", {
        ".zip", ".rar", ".7z", ".tar", ".gz", ".bz2", ".xz", ".tgz",
        ".tbz", ".zst", ".lz", ".iso", ".cab", ".arj",
    }),
    ("安装包", {
        ".exe", ".msi", ".msix", ".appx", ".dmg", ".pkg", ".deb", ".rpm",
        ".apk", ".ipa", ".jar", ".whl",
    }),
    ("代码", {
        ".py", ".pyw", ".ipynb", ".js", ".mjs", ".cjs", ".ts", ".jsx", ".tsx",
        ".java", ".c", ".h", ".cpp", ".cc", ".hpp", ".cs", ".go", ".rs",
        ".rb", ".php", ".swift", ".kt", ".scala", ".sh", ".bash", ".zsh",
        ".ps1", ".bat", ".cmd", ".sql", ".html", ".htm", ".css", ".scss",
        ".sass", ".less", ".vue", ".svelte", ".json", ".xml", ".yml", ".yaml",
        ".toml", ".ini", ".cfg", ".conf", ".lua", ".m", ".dart", ".r", ".asm",
    }),
    ("字体", {".ttf", ".otf", ".woff", ".woff2", ".eot", ".fon"}),
    ("数据与模型", {
        ".db", ".sqlite", ".sqlite3", ".mdb", ".accdb", ".dat", ".bin",
        ".pkl", ".pickle", ".h5", ".hdf5", ".onnx", ".pt", ".pth", ".ckpt",
        ".safetensors", ".parquet", ".feather", ".mat", ".npy", ".npz",
    }),
]

OTHER_CATEGORY = "其他"
ALL_CATEGORIES = [name for name, _ in CATEGORY_RULES] + [OTHER_CATEGORY]

EXT_INDEX: dict[str, str] = {}
for _cat, _exts in CATEGORY_RULES:
    for _ext in _exts:
        EXT_INDEX.setdefault(_ext, _cat)

# 默认不进入这些目录：移动它们会破坏工程、虚拟环境或系统区。
# 系统目录按名称统一排除，整理外接盘 / 双系统挂载盘时同样生效。
DEFAULT_EXCLUDES = {
    ".git", ".svn", ".hg", "node_modules", "__pycache__", ".venv", "venv",
    ".idea", ".vscode",
    "_重复文件",   # 工具自己生成的重复文件回收区
    # Windows 系统目录
    "$recycle.bin", "system volume information", "recovery",
    "windows", "program files", "program files (x86)",
    # macOS 系统 / 元数据目录
    ".trash", ".trashes", ".spotlight-v100", ".fseventsd",
    ".temporaryitems", ".documentrevisions-v100", ".vol",
    # Linux
    "lost+found",
}

# 各平台自动生成的元数据文件，默认跳过（与 --skip-hidden 无关）
DEFAULT_FILE_NAMES = {".ds_store", "thumbs.db", "desktop.ini"}
DEFAULT_FILE_PATTERNS = ("._*",)   # macOS 的 AppleDouble 文件
# macOS 的 .app 等是伪装成文件的目录，拆开移动会破坏程序，整体跳过
DEFAULT_DIR_PATTERNS = (
    "*.app", "*.appex", "*.bundle", "*.framework", "*.plugin",
    "*.photoslibrary", "*.xcodeproj", "*.xcworkspace",
)

LOG_PREFIX = "_organize_log_"


# ---------------------------------------------------------------- 工具函数

def classify(name: str) -> str:
    """按扩展名返回分类名。"""
    ext = Path(name.lower()).suffix
    return EXT_INDEX.get(ext, OTHER_CATEGORY)


def is_excluded(name: str, patterns: set[str]) -> bool:
    low = name.lower()
    if low in DEFAULT_EXCLUDES or low in DEFAULT_FILE_NAMES:
        return True
    if any(fnmatch.fnmatch(low, p) for p in DEFAULT_FILE_PATTERNS):
        return True
    return any(fnmatch.fnmatch(low, p.lower()) for p in patterns)


def is_excluded_dir(name: str, patterns: set[str]) -> bool:
    """目录还要额外排除 macOS 包（.app / .framework 等），避免拆散程序。"""
    low = name.lower()
    return is_excluded(name, patterns) or any(
        fnmatch.fnmatch(low, p) for p in DEFAULT_DIR_PATTERNS)


# 单级文件名上限：Windows 255 个字符，POSIX（macOS / Linux）255 个字节
NAME_MAX = 255


def name_length(text: str) -> int:
    """按当前文件系统计算文件名长度：POSIX 数 UTF-8 字节，Windows 数字符。"""
    return len(text) if os.name == "nt" else len(os.fsencode(text))


def fit_component(stem: str, ext: str, prefix: str = "") -> str:
    """把文件名裁剪到文件系统允许的单级长度，优先保留扩展名。

    macOS / Linux 的上限是 255 字节而不是 255 个字符，中文文件名（每字 3 字节）
    很容易超限，所以这里按字节裁剪；Windows 仍按字符数处理。
    """
    if name_length(prefix + stem + ext) <= NAME_MAX:
        return prefix + stem + ext
    while stem and name_length(prefix + stem + ext) > NAME_MAX:
        stem = stem[:-1]
    stem = stem.rstrip("-_ .") or "未命名"
    while ext and name_length(prefix + stem + ext) > NAME_MAX:
        ext = ext[:-1]
    return prefix + stem + ext


def human_size(num: float) -> str:
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if num < 1024 or unit == "TB":
            return f"{num:.0f} {unit}" if unit == "B" else f"{num:.1f} {unit}"
        num /= 1024
    return f"{num:.1f} TB"


def long_path(path: Path) -> str:
    """Windows 下超长路径自动加扩展前缀，避免 260 字符限制。"""
    raw = str(path)
    if os.name == "nt" and len(raw) >= 240 and not raw.startswith("\\\\?\\"):
        return "\\\\?\\" + os.path.abspath(raw)
    return raw


def date_folder_name(mtime: float, mode: str) -> str:
    lt = time.localtime(mtime)
    if mode == "year":
        return f"{lt.tm_year}年"
    return f"{lt.tm_year}年{lt.tm_mon:02d}月"


# ---------------------------------------------------------------- 文件名规范化

# Windows 不允许出现在文件名里的字符
FORBIDDEN_CHARS = set('<>:"/\\|?*')
# Windows 设备保留名，不能直接作为文件名
RESERVED_NAMES = (
    {"CON", "PRN", "AUX", "NUL"}
    | {f"COM{i}" for i in range(1, 10)}
    | {f"LPT{i}" for i in range(1, 10)}
)


def split_name(name: str) -> tuple[str, str]:
    """拆成 (主体, 扩展名)。.gitignore 这类隐藏文件没有扩展名。"""
    if name.startswith(".") and name.count(".") == 1:
        return name, ""
    index = name.rfind(".")
    if index <= 0:
        return name, ""
    return name[:index], name[index:]


def clean_stem(stem: str, separator: str, lowercase: bool, limit: int) -> str:
    """清理主体部分：去符号、统一分隔符、去首尾杂符、限制长度。"""
    # 全角字母、数字、标点先折叠成半角，方便统一处理
    text = unicodedata.normalize("NFKC", stem)

    kept: list[str] = []
    for ch in text:
        if ch.isspace():
            kept.append(" ")
            continue
        if ch in FORBIDDEN_CHARS:
            continue
        # 点、连字符、下划线是合法分隔符，保留（版本号 v1.2、well-known 之类）
        if ch in ".-_":
            kept.append(ch)
            continue
        # P=标点(含中英文标点)，S=符号(含货币、数学、表情)，C=控制/零宽字符
        if unicodedata.category(ch)[0] in ("P", "S", "C"):
            continue
        kept.append(ch)

    text = "".join(kept)
    text = re.sub(r"\s+", separator, text)
    if separator:
        text = re.sub(re.escape(separator) + r"+", separator, text)
    text = re.sub(r"[-_]{2,}", separator, text)
    text = re.sub(r"\.{2,}", ".", text)
    strip_chars = separator + "-._ "
    text = text.strip(strip_chars)

    if lowercase:
        text = text.lower()

    if len(text) > limit:
        text = text[:limit].strip(strip_chars)

    if not text:
        text = "未命名"
    if text.upper() in RESERVED_NAMES:
        text = "_" + text
    return text


def sanitize_filename(name: str, separator: str = "_",
                      lowercase: bool = False, max_length: int = 120) -> str:
    """把文件名整理成规范形式，扩展名统一小写。"""
    name = name.strip()
    stem, ext = split_name(name)
    ext = ext.strip()
    hidden = stem.startswith(".") and stem.strip(".") != ""
    if hidden:
        stem = stem.lstrip(".")
    new_stem = clean_stem(stem, separator, lowercase, max(1, max_length - len(ext)))
    return fit_component(new_stem, ext.lower(), "." if hidden else "")


@dataclass
class Item:
    src: Path
    dst: Path | None
    category: str
    size: int
    action: str = "organize"   # organize / dedupe / delete
    note: str = ""


@dataclass
class Plan:
    items: list[Item]                       # 归类（含重命名）
    duplicates: list[Item]                  # 重复文件：移走或删除
    groups: list[tuple[Path, list[Path], int]]   # (保留项, 冗余项, 文件大小)
    skipped: list[str]
    scanned: int


# ---------------------------------------------------------------- 扫描与规划

def same_path(a: Path, b: Path) -> bool:
    """判断两个路径是否指向同一个文件。

    macOS（默认 APFS）和 Windows 的文件系统不区分大小写，只改大小写的重命名
    需要用 samefile 判断，否则会被误当成同名冲突而加上 _1 后缀。
    """
    try:
        return os.path.samefile(a, b)
    except (OSError, ValueError):
        return os.path.normcase(os.path.abspath(str(a))) == os.path.normcase(os.path.abspath(str(b)))


def plan_target(folder: Path, name: str, reserved: dict[Path, set[str]],
                src: Path | None = None) -> Path:
    """在目标目录里分配一个不冲突的文件名（不落盘）。

    占用表统一用 casefold 后的名字比较，这样整理结果拿到 Windows / macOS
    上也不会因为大小写撞名；如果目标路径就是源文件本身（只改大小写），不算冲突。
    """
    taken = reserved.setdefault(folder, set())
    key = name.casefold()
    candidate_path = folder / name
    same_file = src is not None and same_path(candidate_path, src)
    if key not in taken and (same_file or not candidate_path.exists()):
        taken.add(key)
        return candidate_path

    stem, suffix = Path(name).stem, Path(name).suffix
    index = 1
    while True:
        candidate = fit_component(f"{stem}_{index}", suffix)
        candidate_key = candidate.casefold()
        if candidate_key not in taken and not (folder / candidate).exists():
            taken.add(candidate_key)
            return folder / candidate
        index += 1


def free_path(dst: Path, src: Path | None = None) -> Path:
    """执行前再确认一次目标不存在，防止计划阶段之后被别的文件占用。"""
    if src is not None and same_path(dst, src):
        return dst
    if not dst.exists():
        return dst
    stem, suffix = dst.stem, dst.suffix
    index = 1
    while True:
        candidate = dst.parent / fit_component(f"{stem}_{index}", suffix)
        if not candidate.exists():
            return candidate
        index += 1


def scan_files(root: Path, args, excludes: set[str]) -> tuple[list[tuple[Path, int, float]], list[str], int]:
    """递归扫描，返回 (路径, 大小, 修改时间) 列表、跳过说明、扫描总数。"""
    files: list[tuple[Path, int, float]] = []
    skipped: list[str] = []
    scanned = 0

    def on_walk_error(exc: OSError) -> None:
        # Linux 上经常有权限不足的目录，记录后继续扫描其他位置
        location = exc.filename or "?"
        skipped.append(f"{location}（无法进入目录：{exc.strerror or exc}）")

    for dirpath, dirnames, filenames in os.walk(
            root.resolve(), followlinks=False, onerror=on_walk_error):
        current = Path(dirpath)
        dirnames[:] = [
            d for d in dirnames
            if not is_excluded_dir(d, excludes)
            and not (args.skip_hidden and d.startswith("."))
            and not (current / d).is_symlink()
        ]

        for fname in filenames:
            src = current / fname
            if is_excluded(fname, excludes):
                continue
            if fname.startswith(LOG_PREFIX) and fname.endswith(".csv"):
                continue
            if args.skip_hidden and fname.startswith("."):
                continue
            scanned += 1
            if src.is_symlink():
                skipped.append(f"{src}（符号链接，已跳过）")
                continue
            try:
                file_stat = src.stat()
            except OSError as exc:
                skipped.append(f"{src}（无法读取：{exc}）")
                continue
            if not stat_module.S_ISREG(file_stat.st_mode):
                # Linux 上的 FIFO / 套接字 / 设备文件等，移动或读内容都没有意义
                skipped.append(f"{src}（不是普通文件，已跳过）")
                continue
            files.append((src, file_stat.st_size, file_stat.st_mtime))

    return files, skipped, scanned


def shorten(text: str, limit: int = 32) -> str:
    return text if len(text) <= limit else "…" + text[-(limit - 1):]


class HashProgress:
    """MD5 计算进度：终端里单行原地刷新，被重定向时按比例打行。"""

    def __init__(self, total_files: int, total_bytes: int, stream=None):
        self.stream = stream or sys.stdout
        self.total_files = max(1, total_files)
        self.total_bytes = max(1, total_bytes)
        self.files_done = 0
        self.bytes_done = 0
        self.current = ""
        self.tty = bool(getattr(self.stream, "isatty", lambda: False)())
        self.start = time.monotonic()
        self.last_render = self.start
        self.line_width = 0
        self.next_report = 10

    def add_bytes(self, count: int, name: str = "") -> None:
        self.bytes_done += count
        if name:
            self.current = name
        now = time.monotonic()
        if now - self.last_render >= 0.1:
            self.render(now)

    def file_done(self, name: str = "") -> None:
        self.files_done += 1
        if name:
            self.current = name
        self.render(time.monotonic(), force=True)

    def render(self, now: float, force: bool = False) -> None:
        pct = min(100.0, self.bytes_done * 100 / self.total_bytes)
        elapsed = max(0.001, now - self.start)
        speed = self.bytes_done / elapsed
        text = (f"MD5 {self.files_done}/{self.total_files}  {pct:5.1f}%  "
                f"{human_size(self.bytes_done)}/{human_size(self.total_bytes)}  "
                f"{human_size(speed)}/s  {shorten(self.current)}")
        self.last_render = now

        if self.tty:
            pad = max(0, self.line_width - len(text))
            self.stream.write("\r" + text + " " * pad)
            self.stream.flush()
            self.line_width = len(text)
            return

        if force and (pct >= self.next_report or self.files_done >= self.total_files):
            print(text, flush=True)
            while self.next_report <= pct:
                self.next_report += 10

    def finish(self) -> None:
        elapsed = time.monotonic() - self.start
        if self.tty:
            self.render(time.monotonic(), force=True)
            self.stream.write("\n")
            self.stream.flush()
        print(f"MD5 计算完成：{self.files_done} 个文件，用时 {elapsed:.1f} 秒")


def file_md5(path: Path, chunk: int = 1 << 20, on_chunk=None) -> str:
    """分块计算 MD5，避免大文件占内存；on_chunk 用于汇报进度。"""
    digest = hashlib.md5()
    with open(long_path(path), "rb") as fh:
        while True:
            block = fh.read(chunk)
            if not block:
                break
            if on_chunk is not None:
                on_chunk(len(block))
            digest.update(block)
    return digest.hexdigest()


def keep_sort_key(entry: tuple[Path, int, float], rule: str):
    path, _size, mtime = entry
    depth = len(path.parts)
    if rule == "newest":
        return (-mtime, depth, str(path).lower())
    if rule == "shortest":
        return (depth, mtime, str(path).lower())
    return (mtime, depth, str(path).lower())  # oldest，默认


def find_duplicate_groups(files: list[tuple[Path, int, float]], args,
                          skipped: list[str]) -> list[tuple[Path, list[Path], int]]:
    """先按大小分桶，再对同大小文件算 MD5，返回重复组。"""
    by_size: dict[int, list[tuple[Path, int, float]]] = {}
    for entry in files:
        if entry[1] < args.dedupe_min_size:
            continue
        by_size.setdefault(entry[1], []).append(entry)

    candidates = [group for group in by_size.values() if len(group) > 1]
    candidates_count = sum(len(group) for group in candidates)
    total_bytes = sum(entry[1] for group in candidates for entry in group)

    progress = HashProgress(candidates_count, total_bytes) if candidates_count else None
    if progress:
        print(f"开始计算 MD5：{candidates_count} 个同大小文件，共 {human_size(total_bytes)}")
    groups: list[tuple[Path, list[Path], int]] = []
    hashed = 0
    for group in candidates:
        buckets: dict[tuple[int, str], list[tuple[Path, int, float]]] = {}
        for entry in group:
            path = entry[0]
            if progress:
                progress.current = path.name
            try:
                digest = file_md5(path, on_chunk=(
                    (lambda n, name=path.name: progress.add_bytes(n, name))
                    if progress else None
                ))
            except OSError as exc:
                skipped.append(f"{path}（计算 MD5 失败：{exc}）")
                continue
            hashed += 1
            buckets.setdefault((entry[1], digest), []).append(entry)
            if progress:
                progress.file_done(path.name)

        for same in buckets.values():
            if len(same) < 2:
                continue
            same.sort(key=lambda e: keep_sort_key(e, args.dedupe_keep))
            groups.append((
                same[0][0],
                [entry[0] for entry in same[1:]],
                same[0][1],
            ))

    if progress:
        progress.finish()
        print(f"已对 {hashed} 个同大小文件计算 MD5，共 {len(groups)} 组重复")
    return groups


def collect(root: Path, dest: Path, args, excludes: set[str]) -> Plan:
    root_abs = root.resolve()
    files, skipped, scanned = scan_files(root_abs, args, excludes)
    reserved: dict[Path, set[str]] = {}
    items: list[Item] = []
    duplicates: list[Item] = []

    # 1. 去重：先找出内容重复的文件，决定保留哪份
    groups: list[tuple[Path, list[Path], int]] = []
    dropped: set[Path] = set()
    if args.dedupe:
        groups = find_duplicate_groups(files, args, skipped)
        stamp = time.strftime("%Y%m%d_%H%M%S")
        dup_root = dest / "_重复文件" / stamp
        for keep, drops, size in groups:
            for path in drops:
                dropped.add(path)
                if args.dedupe_action == "report":
                    continue
                if args.dedupe_action == "delete":
                    duplicates.append(Item(path, None, classify(path.name), size,
                                           action="delete",
                                           note=f"与 {keep.name} 内容相同"))
                else:
                    try:
                        rel = path.relative_to(root_abs)
                    except ValueError:
                        rel = Path(path.name)
                    dst = plan_target(dup_root / rel.parent, rel.name, reserved, path)
                    duplicates.append(Item(path, dst, classify(path.name), size,
                                           action="dedupe",
                                           note=f"与 {keep.name} 内容相同"))

    # 2. 归类 + 重命名
    for src, size, mtime in files:
        if src in dropped:
            continue

        fname = src.name
        category = classify(fname)
        new_name = sanitize_filename(
            fname,
            separator=args.separator,
            lowercase=args.lowercase,
            max_length=args.max_name_length,
        ) if args.rename else fname

        if args.keep_structure:
            try:
                rel_parent = src.parent.relative_to(root_abs)
            except ValueError:
                rel_parent = Path()
            folder = dest / category / rel_parent
        else:
            folder = dest / category

        if args.date_folder != "none":
            folder = folder / date_folder_name(mtime, args.date_folder)

        dst = plan_target(folder, new_name, reserved, src)
        if dst == src:  # 位置和名字都没变，说明已经整理过
            continue
        items.append(Item(src, dst, category, size))

    return Plan(items, duplicates, groups, skipped, scanned)


# ---------------------------------------------------------------- 执行

def execute(items: list[Item], dest: Path, args) -> Path:
    copy_mode = args.copy
    log_path = free_path(dest / f"{LOG_PREFIX}{time.strftime('%Y%m%d_%H%M%S')}.csv")
    os.makedirs(long_path(log_path.parent), exist_ok=True)
    ok = fail = dup = dead = 0

    with open(long_path(log_path), "w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(["time", "action", "src", "dst", "status", "note"])

        for item in items:
            stamp = time.strftime("%Y-%m-%d %H:%M:%S")

            # 复制模式下不处理重复文件：既不删源文件，也不重复复制
            if item.action in ("dedupe", "delete") and copy_mode:
                writer.writerow([stamp, "skip", str(item.src), "", "skip",
                                 "复制模式：重复文件只报告不处理"])
                fh.flush()
                continue

            if item.action == "delete":
                try:
                    os.remove(long_path(item.src))
                    dead += 1
                    writer.writerow([stamp, "delete", str(item.src), "", "ok", item.note])
                except Exception as exc:  # noqa: BLE001
                    fail += 1
                    writer.writerow([stamp, "delete", str(item.src), "", "fail", str(exc)])
                    print(f"  [失败] 删除 {item.src}：{exc}")
                fh.flush()
                continue

            final_dst = free_path(item.dst, item.src)
            os.makedirs(long_path(final_dst.parent), exist_ok=True)
            action = "copy" if copy_mode else ("dedupe" if item.action == "dedupe" else "move")
            try:
                if copy_mode:
                    shutil.copy2(long_path(item.src), long_path(final_dst))
                else:
                    shutil.move(long_path(item.src), long_path(final_dst))
                ok += 1
                if item.action == "dedupe":
                    dup += 1
                writer.writerow([stamp, action, str(item.src), str(final_dst), "ok", item.note])
                fh.flush()
            except Exception as exc:  # noqa: BLE001
                fail += 1
                writer.writerow([stamp, action, str(item.src), str(final_dst), "fail", str(exc)])
                fh.flush()
                print(f"  [失败] {item.src} -> {final_dst}：{exc}")

    summary = f"\n完成：成功 {ok} 个，失败 {fail} 个"
    if dup:
        summary += f"（其中 {dup} 个重复文件已移入 _重复文件/）"
    if dead:
        summary += f"（其中 {dead} 个重复文件已删除，不可回滚）"
    print(summary)
    print(f"操作日志：{log_path}")
    moves = ok - dup if not copy_mode else ok
    if moves or dup:
        note = "（已删除的重复文件无法还原）" if dead else ""
        print("如需回滚：python organize.py --undo \"" + str(log_path) + "\"" + note)
    return log_path


def clean_empty_dirs(root: Path, dest: Path, excludes: set[str]) -> int:
    root_abs = root.resolve()
    dest_abs = dest.resolve()
    removed = 0
    for dirpath, _dirnames, _filenames in os.walk(root_abs, topdown=False):
        path = Path(dirpath)
        if path == root_abs:
            continue
        try:
            rel_root = path.relative_to(root_abs)
        except ValueError:
            continue
        # 排除区（.git、node_modules、.app 包等）一律不清理
        if any(is_excluded_dir(part, excludes) for part in rel_root.parts):
            continue
        try:
            rel = path.relative_to(dest_abs)
        except ValueError:
            rel = None
        if rel is not None and rel.parts and rel.parts[0] in ALL_CATEGORIES:
            continue
        try:
            if not any(path.iterdir()):
                os.rmdir(long_path(path))
                removed += 1
        except OSError:
            pass
    return removed


def undo(log_path: Path) -> int:
    if not os.path.isfile(long_path(log_path)):
        print(f"日志不存在：{log_path}")
        return 1

    with open(long_path(log_path), "r", encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.DictReader(fh))

    restored = errors = 0
    unrecoverable = sum(1 for r in rows if r.get("action") == "delete" and r.get("status") == "ok")
    for row in reversed(rows):
        if row.get("action") not in ("move", "dedupe") or row.get("status") != "ok":
            continue
        src, dst = Path(row["src"]), Path(row["dst"])
        if not dst.exists():
            print(f"  [跳过] 文件已不在原位置：{dst}")
            errors += 1
            continue
        if src.exists():
            print(f"  [跳过] 原位已有同名文件，避免覆盖：{src}")
            errors += 1
            continue
        try:
            os.makedirs(long_path(src.parent), exist_ok=True)
            shutil.move(long_path(dst), long_path(src))
            restored += 1
        except Exception as exc:  # noqa: BLE001
            print(f"  [失败] {dst} -> {src}：{exc}")
            errors += 1

    # 顺手清掉回滚后空掉的分类目录
    parents = {Path(r["dst"]).parent for r in rows
               if r.get("action") in ("move", "dedupe") and r.get("status") == "ok"}
    for parent in parents:
        current = parent
        while current != current.parent and current.exists():
            try:
                if any(current.iterdir()):
                    break
                current.rmdir()
                current = current.parent
            except OSError:
                break

    print(f"\n回滚完成：还原 {restored} 个，异常 {errors} 个")
    if unrecoverable:
        print(f"注意：有 {unrecoverable} 个文件是删除操作，日志无法还原。")
    return 0 if errors == 0 else 2


# ---------------------------------------------------------------- 输出

def print_rules() -> None:
    print("分类规则（按扩展名）：\n")
    for name, exts in CATEGORY_RULES:
        shown = sorted(exts)
        head = "、".join(shown[:14])
        more = f" 等 {len(shown)} 种" if len(shown) > 14 else ""
        print(f"  {name}：{head}{more}")
    print(f"  {OTHER_CATEGORY}：未匹配到以上类型的文件")


def print_plan(plan: Plan, root: Path, dest: Path, args) -> None:
    items = plan.items
    total_size = sum(it.size for it in items)
    renamed = sum(1 for it in items if it.dst is not None and it.dst.name != it.src.name)
    redundant = sum(len(drops) for _keep, drops, _size in plan.groups)
    reclaim = sum(size * len(drops) for _keep, drops, size in plan.groups)

    print(f"扫描目录：{root}")
    print(f"分类目录：{dest}")
    print(f"共发现 {plan.scanned} 个文件，待整理 {len(items)} 个，合计 {human_size(total_size)}"
          + (f"，另 {redundant} 个重复文件" if redundant else "")
          + (f"，跳过 {len(plan.skipped)} 个" if plan.skipped else ""))
    if renamed:
        print(f"其中 {renamed} 个文件名会被规范化重命名")

    detail_limit = None if args.verbose else 3

    # ---- 重复文件
    if args.dedupe:
        action_text = {
            "move": "移入 _重复文件/ 目录",
            "delete": "直接删除",
            "report": "仅报告，不处理",
        }[args.dedupe_action]
        if redundant:
            print(f"\nMD5 去重：{len(plan.groups)} 组重复，{redundant} 个冗余文件，"
                  f"可释放 {human_size(reclaim)}（{action_text}）")
            print(f"保留依据：{ {'oldest': '修改时间最早', 'newest': '修改时间最新', 'shortest': '路径最短'}[args.dedupe_keep] }")
            print("\n重复明细：")
            for keep, drops, size in plan.groups:
                if detail_limit is not None and len(drops) > detail_limit:
                    shown, tail = drops[:detail_limit], len(drops) - detail_limit
                else:
                    shown, tail = drops, 0
                try:
                    keep_display = keep.relative_to(root)
                except ValueError:
                    keep_display = keep
                print(f"  保留 {keep_display}  （{human_size(size)}）")
                for drop in shown:
                    try:
                        drop_display = drop.relative_to(root)
                    except ValueError:
                        drop_display = drop
                    print(f"    重复 {drop_display}")
                if tail:
                    print(f"    …… 该组还有 {tail} 个重复")
        else:
            print("\nMD5 去重：未发现内容重复的文件")

    # ---- 分类统计
    stats: dict[str, list[int]] = {}
    for it in items:
        bucket = stats.setdefault(it.category, [0, 0])
        bucket[0] += 1
        bucket[1] += it.size

    if stats:
        print("\n分类统计：")
        for name, _ in CATEGORY_RULES:
            if name in stats:
                count, size = stats[name]
                print(f"  {name:<6} {count:>5} 个   {human_size(size):>10}")
        if OTHER_CATEGORY in stats:
            count, size = stats[OTHER_CATEGORY]
            print(f"  {OTHER_CATEGORY:<6} {count:>5} 个   {human_size(size):>10}")

    if items:
        print("\n计划明细" + ("：" if detail_limit is None else "（每个分类最多显示 2 条，--verbose 查看全部）："))
    for name in ALL_CATEGORIES:
        group = [it for it in items if it.category == name]
        if not group:
            continue
        print(f"\n[{name}]")
        limit = 2 if detail_limit is not None else None
        for it in (group if limit is None else group[:limit]):
            try:
                src_display = it.src.relative_to(root)
            except ValueError:
                src_display = it.src
            mark = "   （重命名）" if it.dst.name != it.src.name else ""
            print(f"  {src_display}  ->  {it.dst.relative_to(dest)}{mark}")
        if limit is not None and len(group) > limit:
            print(f"  …… 还有 {len(group) - limit} 个")

    if plan.skipped and args.verbose:
        print("\n跳过明细：")
        for line in plan.skipped[:50]:
            print(f"  {line}")


# ---------------------------------------------------------------- 入口

def normalize_input_path(raw: str) -> Path:
    """把用户输入 / 拖入的路径变成 Path。

    macOS / Linux 的终端拖入路径会自动转义空格（`/Users/me/My\\ Folder`），
    Linux 文件管理器还可能加上单引号，这里统一还原。
    """
    text = raw.strip().strip('"').strip("'").strip()
    candidate = Path(text).expanduser()
    if candidate.is_dir():
        return candidate
    if os.name != "nt" and ("\\" in text or "'" in text or '"' in text):
        try:
            parts = shlex.split(text)
        except ValueError:
            parts = []
        if len(parts) == 1:
            unescaped = Path(parts[0]).expanduser()
            if unescaped.is_dir():
                return unescaped
    return candidate


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="按文件类型整理杂乱、多层嵌套的文件夹（默认只预览，不修改任何文件）。",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="示例：\n"
               "  python organize.py \"D:\\下载\"                 # Windows\n"
               "  python3 organize.py \"~/Downloads\"             # macOS / Linux\n"
               "  python3 organize.py \"~/Downloads\" --apply\n"
               "  python3 organize.py \"~/Downloads\" --apply --copy --date-folder year-month\n"
               "  python3 organize.py \"~/Downloads\" --apply --no-rename   # 不动原文件名\n",
    )
    parser.add_argument("target", nargs="?", help="要整理的文件夹路径")
    parser.add_argument("--dest", help="分类目录放在哪里（默认就是被整理的文件夹本身）")
    parser.add_argument("--apply", action="store_true", help="真正执行（默认仅预览）")
    parser.add_argument("--yes", action="store_true", help="执行时跳过二次确认")
    parser.add_argument("--copy", action="store_true", help="复制文件而不是移动")
    parser.add_argument("--keep-structure", action="store_true",
                        help="保留原有子目录层级：分类/原相对路径/文件")
    parser.add_argument("--date-folder", choices=["none", "year", "year-month"],
                        default="none", help="在分类目录下再按修改时间分年 / 年月")
    parser.add_argument("--clean-empty", action="store_true", help="整理后清理已空的目录")
    parser.add_argument("--no-rename", action="store_true",
                        help="保留原始文件名（默认会清理特殊符号、中文标点并规范化）")
    parser.add_argument("--separator", choices=["_", "-", "space", "none"], default="_",
                        help="文件名中空格替换成什么：_（默认）、-、space 保留空格、none 直接去掉")
    parser.add_argument("--lowercase", action="store_true", help="文件名统一转为小写")
    parser.add_argument("--max-name-length", type=int, default=120,
                        help="文件名最大长度（不含扩展名，默认 120）")
    parser.add_argument("--dedupe", action="store_true",
                        help="按 MD5 去重：内容完全相同的文件只保留一份")
    parser.add_argument("--dedupe-action", choices=["move", "delete", "report"],
                        default="move",
                        help="重复文件怎么处理：move 移入 _重复文件/（默认）、delete 直接删除、report 只报告")
    parser.add_argument("--dedupe-keep", choices=["oldest", "newest", "shortest"],
                        default="oldest",
                        help="重复组里保留哪一份：oldest 修改时间最早（默认）、newest 最新、shortest 路径最短")
    parser.add_argument("--dedupe-min-size", type=int, default=1,
                        help="小于该字节数的文件不参与去重，默认 1（跳过 0 字节空文件）")
    parser.add_argument("--skip-hidden", action="store_true", help="跳过以 . 开头的隐藏文件和目录")
    parser.add_argument("--exclude", action="append", default=[],
                        metavar="PATTERN", help="额外排除的目录/文件名（支持 * 通配，可多次使用）")
    parser.add_argument("--verbose", action="store_true", help="显示全部明细")
    parser.add_argument("--allow-root", action="store_true", help="允许对磁盘根目录执行（危险）")
    parser.add_argument("--list", action="store_true", help="查看分类规则")
    parser.add_argument("--interactive", action="store_true",
                        help="没有给出路径时交互式询问（供 .bat / .sh / .command 启动器调用）")
    parser.add_argument("--undo", metavar="LOG", help="按日志文件回滚上一次移动")
    return parser


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass

    args = build_parser().parse_args(argv)
    args.rename = not args.no_rename
    args.separator = {"space": " ", "none": ""}.get(args.separator, args.separator)

    if args.list:
        print_rules()
        return 0

    if args.undo:
        return undo(Path(args.undo).expanduser())

    if not args.target:
        if not args.interactive:
            build_parser().print_help()
            return 1

        # 交互模式：中文提示全部由 Python 输出，避免批处理编码问题
        print("文件分类整理工具\n")
        print_rules()
        print("\n把要整理的文件夹拖到这里，或粘贴路径后回车（直接回车退出）：")
        while True:
            try:
                raw = input("> ").strip().strip('"').strip("'")
            except (EOFError, KeyboardInterrupt):
                print("\n已退出。")
                return 0
            if not raw:
                print("已退出。")
                return 0
            candidate = normalize_input_path(raw)
            if candidate.is_dir():
                args.target = str(candidate)
                break
            print(f"不是有效的文件夹：{raw}，请重新输入（直接回车退出）：")

    root = Path(args.target).expanduser()
    if not root.exists() or not root.is_dir():
        print(f"目录不存在或不是文件夹：{root}")
        return 1
    root = root.resolve()

    if root.parent == root and not args.allow_root:
        print(f"拒绝整理磁盘根目录：{root}\n如确认要这么做，请加 --allow-root。")
        return 1

    dest = Path(args.dest).expanduser().resolve() if args.dest else root

    excludes = set(args.exclude)
    plan = collect(root, dest, args, excludes)

    print_plan(plan, root, dest, args)

    todo = plan.items + plan.duplicates
    if not todo:
        if plan.groups:
            print("\n重复文件已在上方列出（仅报告模式，未做处理）。")
        else:
            print("\n没有需要整理的文件。")
        return 0

    if not args.apply:
        print("\n以上为预览，未改动任何文件。确认无误后加 --apply 执行。")
        return 0

    delete_count = sum(1 for it in todo if it.action == "delete")
    if args.dedupe_action == "delete" and delete_count and not args.yes:
        print(f"\n警告：本次将永久删除 {delete_count} 个重复文件，删除后无法通过日志恢复。")
        answer = input("确认删除请输入 DELETE，其他任意输入取消：").strip()
        if answer != "DELETE":
            print("已取消，未改动任何文件。")
            return 0
    elif not args.yes:
        answer = input("\n确认按上述计划处理这些文件？[y/N] ").strip().lower()
        if answer not in ("y", "yes"):
            print("已取消，未改动任何文件。")
            return 0

    print()
    if args.copy:
        print("复制模式：源文件会保留在原位置，重复文件只报告不处理。")
    log_path = execute(todo, dest, args)

    if args.clean_empty:
        removed = clean_empty_dirs(root, dest, excludes)
        print(f"清理空目录：{removed} 个")

    return 0 if log_path else 1


if __name__ == "__main__":
    raise SystemExit(main())
