#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# dependencies = []
# ///
"""Prepare the financial ledger while the pipeline is stopped."""

import argparse
import os
import re
import shutil
import subprocess
from pathlib import Path

from pacioli_paths import (
    ALL_TRANSACTIONS_CSV,
    ENRICHED_CSV,
    LABEL_HISTORY,
    LABELS_DIR,
    LEDGER,
    RAW_DIR,
    REPORTS_DIR,
    ROOT,
    SPENDING_HTML,
)

REPORTS = (ALL_TRANSACTIONS_CSV, ENRICHED_CSV, SPENDING_HTML)
GIT_POINTER = f"gitdir: {os.path.relpath(LABEL_HISTORY, LABELS_DIR)}\n"


def check_directory(path: Path) -> None:
    if path.is_symlink() or not path.is_dir():
        raise SystemExit("Expected a real directory. Review the installation before sharing.")


def check_file(path: Path) -> None:
    if path.is_symlink() or not path.is_file() or path.stat().st_nlink != 1:
        raise SystemExit("Expected a regular file without links. Review the installation before sharing.")


def check_raw(raw: Path) -> None:
    check_directory(raw)
    for account in raw.iterdir():
        check_directory(account)
        for dump in account.iterdir():
            check_file(dump)
            if not re.fullmatch(r"\d{4}-\d{2}-\d{2}\.json", dump.name):
                raise SystemExit("Unexpected file in raw history. Review it before sharing.")


def check_labels(labels: Path) -> None:
    check_directory(labels)
    git = labels / ".git"
    if labels == LABELS_DIR:
        check_directory(LABEL_HISTORY)
        check_file(git)
        if git.read_text() != GIT_POINTER:
            raise SystemExit("Unexpected label history location.")
    elif git.exists(follow_symlinks=False):
        check_directory(git)
    if git.exists():
        result = subprocess.run(["git", "-C", labels, "rev-parse", "--show-toplevel"], capture_output=True, text=True)
        if result.returncode or Path(result.stdout.strip()) != labels:
            raise SystemExit("The labels must have their own working Git repository.")

    for entry in labels.iterdir():
        if entry == git:
            continue
        check_file(entry)
        if entry.name not in {"patterns.json", "manual_assignments.json", "ai_instructions.md"} and not re.fullmatch(
            r"llm_cache(_v\d+)?\.json", entry.name
        ):
            raise SystemExit("Unexpected file in label data. Review it before sharing.")


def check_ledger() -> None:
    check_directory(LEDGER)
    if set(LEDGER.iterdir()) != {RAW_DIR, LABELS_DIR, REPORTS_DIR}:
        raise SystemExit("Expected only raw/, labels/ and reports/ in ledger/. Refusing to merge.")
    check_raw(RAW_DIR)
    check_labels(LABELS_DIR)
    check_directory(REPORTS_DIR)
    for report in REPORTS_DIR.iterdir():
        check_file(report)
        if report not in REPORTS:
            raise SystemExit("Unexpected report. Review it before sharing.")


def setup(migrate: bool) -> None:
    if not shutil.which("git"):
        raise SystemExit("Install Git before setting up the ledger.")
    legacy = {ROOT / "raw": RAW_DIR, ROOT / "data": LABELS_DIR}
    legacy.update({ROOT / report.name: report for report in REPORTS})
    moves = {p: dest for p, dest in legacy.items() if p.exists(follow_symlinks=False)}
    if moves and not migrate:
        raise SystemExit("Existing data found. Review raw/ and data/, then run 'uv run setup_ledger.py --migrate'.")
    if LEDGER.exists(follow_symlinks=False):
        if moves:
            raise SystemExit("Both layouts exist. Refusing to merge.")
        check_ledger()
        return
    if LABEL_HISTORY.exists(follow_symlinks=False):
        raise SystemExit("Found .labels.git without a ledger. Check the private history before continuing.")

    for source, target in moves.items():
        if target == RAW_DIR:
            check_raw(source)
        elif target == LABELS_DIR:
            check_labels(source)
        else:
            check_file(source)

    LEDGER.mkdir(mode=0o700)
    REPORTS_DIR.mkdir()
    old_git = ROOT / "data" / ".git"
    if old_git.exists():
        old_git.rename(LABEL_HISTORY)
    for source, target in moves.items():
        source.rename(target)
    RAW_DIR.mkdir(exist_ok=True)
    LABELS_DIR.mkdir(exist_ok=True)
    if not LABEL_HISTORY.exists():
        subprocess.run(["git", "init", "-q", f"--separate-git-dir={LABEL_HISTORY}", LABELS_DIR], check=True)
    # A relative gitfile keeps the checkout relocatable and the host path private.
    (LABELS_DIR / ".git").write_text(GIT_POINTER)
    check_ledger()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--migrate", action="store_true", help="move the old raw data, labels and reports into ledger/")
    setup(parser.parse_args().migrate)
    print("Ledger ready. Review its contents before mounting it read-only.")
