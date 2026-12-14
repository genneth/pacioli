# Pacioli

![Luca Pacioli](https://upload.wikimedia.org/wikipedia/commons/c/c8/Luca_Pacioli_in_the_Summa.jpg)

Personal finance tracker using Open Banking (GoCardless) and agentic
classification.

## Explanation

Pacioli keeps immutable bank responses in `ledger/raw/`. You can change
the labels and rebuild the reports without changing the original transactions.

Categorization resolves through a fixed hierarchy — manual assignment, matched
transfers, zero amounts, regex patterns, then the AI cache. The agent's job is
to fill the bottom of that stack and to promote confident decisions upward as
evidence accumulates.

## Tutorial

Ask the agent to run the **onboarding** skill. It walks through:

1. Installing dependencies and preparing the ledger (`uv sync` and `uv run setup_ledger.py`)
2. Creating `.env` with GoCardless credentials and your transfer name
3. Linking bank accounts via GoCardless Open Banking
4. Fetching the first batch of transactions
5. Discovering spending categories from real data
6. Building personal labelling heuristics (`ledger/labels/ai_instructions.md`)

Onboarding is idempotent — safe to restart if interrupted.

## How-to

### Upgrade an existing checkout

Stop the pipeline. Review the old `raw/` and `data/` directories for unrelated
files, then run these commands from the checkout root.

```bash
uv run setup_ledger.py --migrate
git -C ledger/labels status
```

The migration moves the transaction history, labelling files and three standard
reports. It preserves the private label repository and any uncommitted edits.
If both layouts exist, setup stops. Check the two trees before moving anything
else. Running `uv run setup_ledger.py` again checks the finished layout.

### Give another application read access

Mount only `ledger/` read-only. Anyone with access can read the full bank
history, account identifiers, personal labelling notes and reports. Run
`uv run setup_ledger.py` with the pipeline stopped to check for unexpected
files and links. This checks the layout only. Review the contents before
sharing and keep credentials and scratch files outside the mount.

### Run a daily pass

Ask for a **daily pass**. The agent syncs from the bank, labels anything new,
refreshes the spending chart, and commits the private `ledger/labels/` repo. It also
reads the sync output for per-account failures, which do not surface as a
non-zero exit.

### Other things to ask for

| Ask | What happens |
|-----|--------------|
| "What's uncategorized?" | Lists transactions missing a label |
| "Automate [merchant]" | Proposes a regex pattern for a recurring merchant |
| "Audit my patterns" | Finds overlapping or dead rules |
| "Clean up the cache" | Removes labels now shadowed by patterns |
| "Are my connections healthy?" | Reports expired or stale bank connections |
| "Renew my connections" | Issues authorisation links for anything lapsed |

## Reference

### Local storage

| Path | Contents |
|------|----------|
| `ledger/raw/` | Original JSON responses by account and date |
| `ledger/labels/` | Patterns, manual assignments, AI cache and personal heuristics |
| `ledger/reports/` | `all_transactions.csv`, `enriched_transactions.csv` and `spending_viz.html` |
| `.labels.git/` | Private label history and Git configuration |
| `.env`, `token.json`, `pii_patterns.json` | Credentials, local configuration and privacy checks |
| `downloads/` | Private scratch space for local agents |

All these paths are ignored by the public repository. The file
`ledger/labels/.git` points to `../../.labels.git`. Keep both directories
together when backing up the checkout privately.

### Project guides

| Document | Covers |
|----------|--------|
| [docs/gocardless.md](docs/gocardless.md) | GoCardless objects, endpoints, statuses, and constraints |
| [AGENTS.md](AGENTS.md) | Architecture, data schemas, and project conventions |
| [skills/ops/SKILL.md](skills/ops/SKILL.md) | The transaction pipeline |
| [skills/onboarding/SKILL.md](skills/onboarding/SKILL.md) | First-time setup |
| `ledger/labels/ai_instructions.md` | Personal labelling heuristics (private, gitignored) |
