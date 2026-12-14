"""Logging and transaction loading shared by the CLI scripts."""

import logging
from pathlib import Path

import polars as pl

from pacioli_paths import LABELS_DIR, RAW_DIR
from transaction_loader import Transaction, load_transactions
from transaction_manager import TransactionManager


def setup_logging(level: int = logging.INFO) -> None:
    """One logging config for all scripts.

    Agent-facing scripts (find_uncategorized, test_pattern, ...) pass
    logging.WARNING so their stdout stays parseable; pipeline scripts use the
    INFO default.
    """
    logging.basicConfig(level=level, format="%(asctime)s %(levelname)8s %(message)s")


def load_enriched(
    raw_dir: str | Path = RAW_DIR, data_dir: str | Path = LABELS_DIR
) -> tuple[list[Transaction], TransactionManager, pl.DataFrame]:
    """Load raw transactions, build the manager, and enrich — the standard triple."""
    rows = load_transactions(raw_dir)
    tm = TransactionManager(data_dir)
    return rows, tm, tm.enrich_transactions(rows)
