"""Package the whole project into ``stock_market_dashboard.zip``.

Usage:
    python create_zip.py
    python create_zip.py --output dist/stock_market_dashboard.zip
"""

from __future__ import annotations

import argparse
import zipfile
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
DEFAULT_OUTPUT = PROJECT_ROOT / "stock_market_dashboard.zip"
ARCHIVE_ROOT = "stock-dashboard"

EXCLUDED_DIRS = {
    ".git",
    ".venv",
    "venv",
    "env",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    ".idea",
    ".vscode",
    "node_modules",
    "build",
    "dist",
}

EXCLUDED_FILES = {".DS_Store", "Thumbs.db", "secrets.toml"}
EXCLUDED_SUFFIXES = {".pyc", ".pyo", ".zip", ".log"}


def should_include(path: Path) -> bool:
    if any(part in EXCLUDED_DIRS for part in path.parts):
        return False
    if path.name in EXCLUDED_FILES:
        return False
    if path.suffix.lower() in EXCLUDED_SUFFIXES:
        return False
    if path.name.startswith(".env"):
        return False
    return True


def collect_files(output: Path) -> list[Path]:
    return [
        path
        for path in sorted(PROJECT_ROOT.rglob("*"))
        if path.is_file()
        and path.resolve() != output
        and should_include(path.relative_to(PROJECT_ROOT))
    ]


def create_zip(output: Path = DEFAULT_OUTPUT) -> Path:
    output = Path(output).resolve()
    output.parent.mkdir(parents=True, exist_ok=True)

    files = collect_files(output)
    if not files:
        raise RuntimeError("No files found to archive.")

    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for file_path in files:
            relative = file_path.relative_to(PROJECT_ROOT)
            archive.write(file_path, arcname=str(Path(ARCHIVE_ROOT) / relative))

    size_mb = output.stat().st_size / (1024 * 1024)
    print(f"Created {output} ({size_mb:.2f} MB) with {len(files)} files:")
    for file_path in files:
        print(f"  - {file_path.relative_to(PROJECT_ROOT)}")
    return output


def main() -> None:
    parser = argparse.ArgumentParser(description="Zip the stock dashboard project.")
    parser.add_argument("--output", "-o", default=str(DEFAULT_OUTPUT), help="Output zip path.")
    args = parser.parse_args()
    create_zip(Path(args.output))


if __name__ == "__main__":
    main()
