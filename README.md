# Fleet Agent 🔥

> 📖 **Baru di sini? Baca [`WHY-(Fleet).md`](WHY-(Fleet).md)** — intro, keunggulan, dan apa yang bikin (Fleet) beda.

> 🚀 **Setup & demo:** `./install.sh` then `./demo.sh` — see `RELEASE.md` for the full release & demo guide.
>
> ▶️ **See it work in 10 seconds:** `./demo.sh` — runs the router, legal gate, autonomous loop, and hunt-planner live (offline, zero target contact).

**Sovereign Autonomous Agent Framework** — 159 skills (descriptive-named), 77 runnable tools, 458 tests, production-grade.

## Quick Start

```bash
unzip Fleet.zip && cd Fleet
./install.sh          # checks Python, verifies integrity, runs 458 tests
./demo.sh             # live showcase (router, gate, autopilot, hunt-plan)
```

Core needs only **Python 3.8+** (standard library). Optional crypto/web3 tools use `pip install` where flagged. New here? Read [`WHY-(Fleet).md`](WHY-(Fleet).md) → [`GUIDE.md`](GUIDE.md) → [`BUGBOUNTY-GUIDE.md`](BUGBOUNTY-GUIDE.md).

## CLI Commands

```bash
Fleet scan                    # Run revenue engine scan
Fleet auth <challenge> <sig> # Verify team auth signature
Fleet bridge status          # HermesBridge cross-chain status
Fleet treasury [daily|weekly|monthly]  # P&L cost ledger report
Fleet deploy-gateway         # Gateway manager deployment
Fleet dashboard [--serve PORT]  # Live web dashboard
Fleet eval <label>           # Agentic eval suite
Fleet watchdog tick          # Self-healing watchdog check
Fleet reflection cycle       # Self-improvement reflection
Fleet triage                 # Inbox notification triage
Fleet integrity verify       # Skill integrity checks
Fleet model list|add|remove  # LLM model registry
Fleet upgrade <zip> [--dry-run]  # Version upgrade
Fleet version                # Version + tool summary
```

## Architecture

- **159 Skills** — On-demand modules for crypto, DevOps, content, automation, CTF, and more
- **77 Tools** — Core engine: revenue, cost ledger, reflection, eval, watchdog, swarm, model registry
- **Hermes Runtime** — Multi-chain Web3 ops: swap, bridge, DeFi, NFT, MEV
- **Zero Required Deps** — Core runs on Python stdlib; optional extras for crypto/web3

## License

Commercial license — single-buyer use. See LICENSE. Redistribution/resale of source prohibited without written permission.

## Architecture
See `docs/ARCHITECTURE.md` for the full design reference and `FLOWMAP.md` for the live flow.
