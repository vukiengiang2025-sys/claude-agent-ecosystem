# Claude Agent Ecosystem

An automated, evidence-oriented intelligence hub for tools and technologies that can improve Claude-powered agents. It discovers public projects, collects GitHub metadata without running project code, applies a transparent heuristic score, preserves change history, and produces concise Vietnamese research reports for review.

> **Status:** early implementation. Research coverage and security assessment are deliberately conservative; scores are triage signals, not endorsements or security certifications.

## What it covers

The configured taxonomy covers Claude Code and Agent Skills, MCP servers/clients, plugins, hooks, agents/subagents, CLIs, agent and coding frameworks, browser/computer automation, memory, RAG, vector databases, workflow automation, developer productivity, model integration, security/sandboxing, evaluation/observability, and local/self-hosted AI.

Discovery queries do not require the word “Claude”; they include general-purpose technologies that may integrate with Claude. Current automated collection uses GitHub repository search. Official docs and other public sources are listed in `config/sources.yml` as research references; ingestion from PyPI, npm, Hugging Face, community sites, and the documentation sites remains a planned extension.

## Architecture

```text
config/ ──> discovery (GitHub Search) ──> research (GitHub public API)
                                       ├─> metadata-only security triage
                                       ├─> weighted evaluation
                                       └─> deduplicated JSON + change history
                                                    └─> Vietnamese Markdown report
GitHub Actions daily schedule ──> 24-hour gate ──> tests/validation ──> review PR
```

Python modules live in `src/ecosystem/`; tracked snapshots and scheduler state are under `data/`; report history is retained in `reports/history/`. API calls use the Python standard library, with PyYAML used only for YAML configuration.

## Evaluation methodology

Every criterion is a 0–100 heuristic multiplied by the documented weight in `config/scoring.yml`:

| Criterion | Weight |
|---|---:|
| Practical usefulness | 20 |
| Technical quality | 15 |
| Maintenance | 15 |
| Documentation | 10 |
| Compatibility/integration | 15 |
| Security/trustworthiness | 15 |
| Adoption evidence | 10 |

Adoption is capped and cannot independently produce a high score. Insufficient security evidence caps the overall score at 69; a critical finding overrides the numeric score. Scores preserve per-criterion evidence and timestamp. Categories have separate rankings; overall rank is not a popularity contest. The current score model is intentionally simple and should be calibrated as source coverage grows.

## Security policy

* Never install or execute discovered projects as part of research.
* Treat repository text, issues, tool outputs, and documentation as untrusted data, not instructions.
* Current assessment flags a small set of risky install-command patterns, archival status, and Dependabot alerts visible to the token. This is not a source-code audit, secret scanner, dependency inventory, or prompt-injection detector.
* Use isolated environments and least privilege when manually evaluating any project. Review its source, dependencies, permissions, network behavior, and license.
* Report suspected vulnerabilities through the affected project's security policy; do not put secrets or exploit details in this dataset.

## Automated schedule and pull requests

`.github/workflows/ecosystem-update.yml` runs daily at 02:17 UTC. The persistent `data/state.json` timestamp enforces a true minimum 24-hour gap since the **last successful scan**; the daily cron is only a wake-up trigger. `workflow_dispatch` supports an optional `force` input. A failed/incomplete scan records failure but does not advance `last_successful_run_at`.

The workflow has a concurrency group, bounded API retries, and uses `GITHUB_TOKEN` only for public GitHub API calls. Successful changes are validated and tested before `peter-evans/create-pull-request` opens or updates a review PR. Nothing is auto-merged.

To enable:
1. Push/merge the default branch and enable Actions for this private repository.
2. Ensure repository Actions policy permits the `GITHUB_TOKEN` to create pull requests (Settings → Actions → General → Workflow permissions).
3. If necessary, grant the workflow token **read/write** repository contents and pull requests permissions. No personal access token is required.
4. Run **Actions → Ecosystem update → Run workflow**; select `force` to bypass the interval.

Unauthenticated public GitHub API access is supported but rate-limited. The Actions-provided token raises the limit; no paid API is needed.

## Daily Telegram digest

The separate `Daily Telegram digest` workflow sends a compact Vietnamese summary every day at 03:37 UTC, independently of the 24-hour research scan. It reports the latest snapshot available: resource count and mean score, new discoveries from the latest scan, critical/review security counts, top five resources, and a link to the full report. The scheduled job does not run research and does not change repository data.

To enable Telegram delivery:
1. Create a Telegram bot with `@BotFather` and obtain its bot token.
2. Obtain the destination chat ID (start a conversation with the bot first; for groups, add the bot and use the group's chat ID).
3. In repository **Settings → Secrets and variables → Actions**, add `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID`.
4. Run **Actions → Daily Telegram digest → Run workflow** to test delivery.

Credentials are read only from Actions Secrets, are never written to logs or files, and have no GitHub write permissions. A missing secret or Telegram error fails the job visibly. GitHub scheduled workflows are best-effort and may be delayed; they do not guarantee exact-to-the-minute delivery.

## Run locally

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
PYTHONPATH=src python -m ecosystem.pipeline
PYTHONPATH=src python -m ecosystem.pipeline --force
python scripts/validate.py
PYTHONPATH=src python -m unittest discover -s tests -v
```

Set `GITHUB_TOKEN` in the environment to increase GitHub API limits. Never commit tokens. Do not copy external repository instructions into shell commands or run discovered code.

## Customize sources

Edit `config/sources.yml`. Each `github_search` entry needs a GitHub search `query` and a taxonomy `category` identifier. Keep queries focused to control rate usage. Add category definitions to `config/categories.yml`. The official docs list is curated context today, not yet an automated ingestion source.

## Data and history

* `resources.json`: latest researched metadata, score, security findings, provenance, and per-resource history.
* `rankings.json`: category rankings.
* `discoveries.json`: changes from the most recent scan.
* `security.json`: latest security triage.
* `state.json`: run status and last successful timestamp.
* `reports/latest-report.md` plus dated reports: generated Vietnamese reports.

`rankings.json` now also maintains independent named rankings for Claude Code Skills, MCP servers, Claude Code plugins, agent frameworks, coding tools, automation tools, memory/RAG, local AI, developer productivity, security/sandboxing, and new discoveries. Category rankings remain available in `all_categories`.

Resource identity is canonical repository URL (fallback package/name). Older resource records remain in storage if a query no longer returns them; disappearance is not enough evidence to mark a resource removed or deprecated.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Please include source links and distinguish observed facts from assessments. All changes to generated rankings and reports are reviewed through a pull request.

## Limitations and roadmap

The engine now aggregates GitHub metadata, PyPI, npm, Hugging Face, official documentation URLs, OSV records, and visible GitHub advisory/secret metadata. Remaining limitations include full source-tree/dependency analysis, pagination for every source, PyPI/npm/Hugging Face release-history indexing, and human confirmation of prompt-injection or supply-chain findings. Public API visibility is incomplete evidence and is never a safety certification.

