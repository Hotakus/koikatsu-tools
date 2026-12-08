"""清理工具产物：下载文件与 benchmark 输出。

只清理本工具自己产出的文件，不触碰 UserData/、mods/ 或源码。
"""

from __future__ import annotations

from pathlib import Path


BENCHMARK_FILES = ("results.md", "results.csv")


def scan(downloads_dir: Path, benchmarks_dir: Path | None = None,
         include_benchmarks: bool = False) -> list[Path]:
    """列出可清理的文件：downloads 目录下的文件，可选加上 benchmark 产物。"""
    files: list[Path] = []
    if downloads_dir.is_dir():
        files.extend(p for p in sorted(downloads_dir.iterdir()) if p.is_file())
    if include_benchmarks and benchmarks_dir is not None:
        for name in BENCHMARK_FILES:
            path = benchmarks_dir / name
            if path.is_file():
                files.append(path)
    return files


def run(downloads_dir: Path, benchmarks_dir: Path | None = None,
        include_benchmarks: bool = False, dry_run: bool = True) -> dict:
    """扫描并可选删除。dry_run=True 时只返回清单。"""
    files = scan(downloads_dir, benchmarks_dir, include_benchmarks)
    total = sum(p.stat().st_size for p in files)
    if not dry_run:
        for path in files:
            path.unlink()
    return {
        "files": [str(p) for p in files],
        "total_bytes": total,
        "deleted": not dry_run,
    }
