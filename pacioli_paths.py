"""Paths belong to this checkout, regardless of the process working directory."""

from pathlib import Path

ROOT = Path(__file__).resolve().parent
ENV_FILE = ROOT / ".env"
TOKEN_FILE = ROOT / "token.json"
LABEL_HISTORY = ROOT / ".labels.git"

# Only this subtree is intended for read-only access to the finances.
LEDGER = ROOT / "ledger"
RAW_DIR = LEDGER / "raw"
LABELS_DIR = LEDGER / "labels"
REPORTS_DIR = LEDGER / "reports"
ALL_TRANSACTIONS_CSV = REPORTS_DIR / "all_transactions.csv"
ENRICHED_CSV = REPORTS_DIR / "enriched_transactions.csv"
SPENDING_HTML = REPORTS_DIR / "spending_viz.html"


def require_ledger() -> None:
    if not RAW_DIR.is_dir() or not LABELS_DIR.is_dir() or not REPORTS_DIR.is_dir():
        raise FileNotFoundError("Run 'uv run setup_ledger.py' first. Use --migrate for an existing installation.")
