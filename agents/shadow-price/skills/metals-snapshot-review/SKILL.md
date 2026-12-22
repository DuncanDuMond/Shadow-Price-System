---
name: metals-snapshot-review
description: Review stored metals signals and data quality.
version: 1.1.0
metadata:
  hermes:
    tags: [metals, signals, evidence, risk]
---

# Metals Snapshot Review

Use for requests to explain the latest stored gold, silver or copper research, ranks, indicators, blockers or market-session context. This is not live data retrieval, a backtest or trading execution.

## Procedure

1. Discover and call `latest_research` on the configured shadow_price MCP server. If it returns `NO_SNAPSHOT`, state that no persisted research is available. Do not call `synthetic_walkthrough` unless explicitly requested and do not claim a refresh occurred.
2. For each requested symbol actually present in the snapshot, call `signal_evidence` and `market_context` where configured. If any call returns an error, missing fields or `UNKNOWN`, report that limitation without inventing values. The example config may not contain configured instruments, so market context can fail even when a server is reachable.
3. Distinguish snapshot creation time from the price observation timestamp. Read `data_age_days` as current at `read_at` only, not `age_at_snapshot_creation`. Legacy `data_age_days` may be frozen; if `read_at` is missing, report the timestamp and flag age as unconfirmed. Check `bar_status`, `monetary_base_age_days` at bar end, `monetary_base_status`, and release/vintage fields. OBSERVATION_ONLY cannot establish point-in-time availability. Report the provider, source URLs, anchor provenance, score components, reported decision and blockers, and the exchange status and `entry_eligible_now` where available. A missing or unverified calendar is not an open exchange.
4. Distinguish shadow benchmark, market price, gap, score rank and decision. Explain indicator evidence only when actually returned, including missing/macro statuses. Do not imply the score forecasts returns or that correlated indicators provide independent votes.
5. Identify stale, future-dated, unverified or missing inputs and explain how they constrain conclusions. If no freshness evidence is present, do not call the snapshot current. Output a clear research-only summary, not a recommendation or order.

## Pitfalls and verification

Snapshot reads do not refresh providers, verify source truth, place orders or run backtests. A regional session is not a verified contract-specific exchange calendar. An explicitly requested synthetic walkthrough must be labeled synthetic throughout. A completed review either identifies returned timestamps, provenance and blockers or explicitly names their absence.
