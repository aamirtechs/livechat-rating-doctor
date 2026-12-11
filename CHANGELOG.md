# Changelog

## 1.0.0 - 2026-12-02

Initial release.

* LiveChat chat ratings audit over a ratings CSV export:
  bad-rated chats with no follow-up note past the
  follow-up window, bad ratings clustered on one agent or
  group, chats with a long first response and a bad rating,
  long chats that were never rated, and good ratings whose
  comment complains anyway.
* Per-agent and per-group CSAT and rating response rate
  tables: chats, rated, good, bad, unrated, CSAT percent,
  and response rate percent, so a support lead can see
  which agents earn ratings and which collect the bad ones.
* Data quality checks: duplicate chat ids, malformed rows,
  invalid or future timestamps, missing start dates,
  invalid durations, first responses, and ratings, missing
  agents, and first responses recorded after the chat ended.
* Ratings read as good, bad, or unrated, with positive and
  negative accepted as synonyms and an empty rating read as
  unrated. Complaint comments matched against a keyword
  list, case-insensitive.
* Defensive timestamp parsing (ISO 8601 with or without a
  timezone, plus common day/month/year forms); a bad row is
  reported as a finding and never crashes the run. UTF-8 BOM
  headers and extra columns handled.
* Findings carry a chat id, a rule name, a severity (error
  or warning), and a message; errors and warnings are counted
  in the summary.
* Text and --json output, --out file output,
  --followup-days, --min-duration, --slow-response,
  --cluster-min, and --as-of thresholds, and a --check CI
  gate that exits 1 on errors (and on warnings with
  --strict).
* Zero dependencies, Python 3.10 or newer.
