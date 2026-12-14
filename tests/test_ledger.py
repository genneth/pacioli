"""Exercise defaults in an isolated checkout with synthetic bank data."""

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest


@pytest.fixture
def checkout(tmp_path):
    root = Path(__file__).resolve().parents[1]
    for source in root.glob("*.py"):
        shutil.copy(source, tmp_path)
    shutil.copy(root / ".gitignore", tmp_path)
    git(tmp_path, "init", "-q")
    return tmp_path


def git(cwd, *args):
    return subprocess.check_output(["git", *args], cwd=cwd, text=True).strip()


def setup(root, *args, check=True):
    return subprocess.run([sys.executable, "setup_ledger.py", *args], cwd=root, check=check)


def seed(root, label_dir="data"):
    account = root / "raw" / "example"
    account.mkdir(parents=True, exist_ok=True)
    dump = {
        "transactions": {
            "booked": [
                {
                    "internalTransactionId": "test-payment",
                    "bookingDate": "2022-02-02",
                    "transactionAmount": {"amount": "-3.00", "currency": "GBP"},
                    "creditorName": "Example Shop",
                }
            ]
        }
    }
    path = account / "2022-02-03.json"
    path.write_text(json.dumps(dump))
    labels = root / label_dir
    labels.mkdir(exist_ok=True)
    (labels / "patterns.json").write_text('{"Example Category":[{"pattern":"Example","clean_name":"Example Shop"}]}')
    return path


def test_upgrade_preserves_history_and_leaves_private_files_outside(checkout):
    source = seed(checkout)
    original = source.stat()
    data = checkout / "data"
    git(data, "init", "-q")
    git(data, "add", "patterns.json")
    git(data, "-c", "user.name=Test", "-c", "user.email=test@example.invalid", "commit", "-qm", "seed")
    before = git(data, "rev-parse", "HEAD")
    (data / "llm_cache.json").write_text("{}")
    for name in (".env", "token.json", "pii_patterns.json", "downloads/private", "other.csv"):
        path = checkout / name
        path.parent.mkdir(exist_ok=True)
        path.write_text("private")
    outputs = ["all_transactions.csv", "enriched_transactions.csv", "spending_viz.html"]
    for name in outputs:
        (checkout / name).write_text("report")

    assert setup(checkout, check=False).returncode != 0
    assert source.exists()
    setup(checkout, "--migrate")
    setup(checkout)
    ledger = checkout / "ledger"
    assert (ledger / source.relative_to(checkout)).stat().st_ino == original.st_ino
    assert not source.exists()
    for name in outputs:
        assert (ledger / "reports" / name).read_text() == "report"
        assert not (checkout / name).exists()
    assert git(ledger / "labels", "rev-parse", "HEAD") == before
    assert git(ledger / "labels", "status", "--porcelain") == "?? llm_cache.json"
    assert Path(git(ledger / "labels", "rev-parse", "--absolute-git-dir")).parent == checkout
    assert all(p.read_text() != "private" for p in ledger.rglob("*") if p.is_file())
    assert git(checkout, "check-ignore", "ledger/new", ".labels.git/config").splitlines() == [
        "ledger/new",
        ".labels.git/config",
    ]


@pytest.mark.parametrize(
    "hazard",
    ["data/.env", "raw/example/token.json", "ledger/labels", "ledger/.env", "ledger/reports", "symlink", "hardlink"],
)
def test_upgrade_rejects_unsafe_or_ambiguous_layout_before_moving(checkout, hazard):
    source = seed(checkout)
    secret = checkout / "token.json"
    secret.write_text("private")
    if hazard == "symlink":
        (checkout / "data/llm_cache.json").symlink_to(secret)
    elif hazard == "hardlink":
        (checkout / "data/llm_cache.json").hardlink_to(secret)
    else:
        path = checkout / hazard
        path.parent.mkdir(exist_ok=True, parents=True)
        path.touch()
    assert setup(checkout, "--migrate", check=False).returncode != 0
    assert source.exists()
    assert (checkout / "data/patterns.json").exists()
    assert secret.read_text() == "private"


def test_fresh_checkout_sync_enrich_and_chart(checkout):
    setup(checkout)
    ledger = checkout / "ledger"
    assert (ledger / "raw").is_dir()
    assert not (ledger / "downloads").exists()
    assert Path(git(ledger / "labels", "rev-parse", "--show-toplevel")) == ledger / "labels"
    seed(ledger, "labels")
    # Running from inside the share must never put the token there.
    subprocess.run(
        [
            sys.executable,
            "-c",
            """
import sys
from pathlib import Path
sys.path.insert(0, str(Path.cwd().parent))
import update_transactions as sync
from go_cardless_client import Client

client = Client.__new__(Client)
client.token = {"access": "test-access"}
client.save_token()
class FakeBank:
    def get(self, url, params):
        assert url == 'accounts/example/transactions/'
        assert params['date_from'] == '2022-02-02'
        return {"transactions": {"booked": []}}
sync.Client = FakeBank
sync.main()
""",
        ],
        cwd=ledger,
        check=True,
    )
    assert (checkout / "token.json").exists()
    assert not (ledger / "token.json").exists()
    assert len(list((ledger / "raw/example").glob("*.json"))) == 2
    for script in ("enrich_transactions.py", "generate_spending_viz.py"):
        subprocess.run([sys.executable, script], cwd=checkout, check=True)
    assert (ledger / "reports/all_transactions.csv").exists()
    assert "Example Category" in (ledger / "reports/enriched_transactions.csv").read_text()
    assert (ledger / "reports/spending_viz.html").is_file()


@pytest.mark.parametrize("arg", ["--help", "--unknown"])
def test_argument_handling_never_moves_data(checkout, arg):
    source = seed(checkout)
    result = subprocess.run([sys.executable, "setup_ledger.py", arg], cwd=checkout)
    assert source.exists()
    assert not (checkout / "ledger").exists()
    assert result.returncode == (0 if arg == "--help" else 2)


def test_legacy_defaults_require_upgrade(checkout):
    seed(checkout)
    for command in (
        "from transaction_loader import load_transactions; load_transactions()",
        "from transaction_manager import TransactionManager; TransactionManager()",
    ):
        result = subprocess.run([sys.executable, "-c", command], cwd=checkout, capture_output=True, text=True)
        assert result.returncode != 0
        assert "setup_ledger.py" in result.stderr
    assert not (checkout / "ledger").exists()


def test_migration_rejects_broken_label_repository_before_moving(checkout):
    source = seed(checkout)
    (checkout / "data/.git").mkdir()
    assert setup(checkout, "--migrate", check=False).returncode != 0
    assert source.exists()
    assert (checkout / "data/.git").is_dir()


@pytest.mark.parametrize("extra", ["downloads/notes.txt", "labels/.env", "reports/token.json", "raw/example/key"])
def test_setup_rechecks_an_existing_ledger(checkout, extra):
    setup(checkout)
    path = checkout / "ledger" / extra
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("unexpected")
    assert setup(checkout, check=False).returncode != 0
    assert path.read_text() == "unexpected"
