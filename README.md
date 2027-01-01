# livechat-rating-doctor

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://github.com/aamirtechs/livechat-rating-doctor/blob/main/LICENSE) [![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](https://github.com/aamirtechs/livechat-rating-doctor/issues)

A zero-dependency Python CLI that audits a LiveChat chat
ratings CSV export for rating problems: bad-rated chats
with no follow-up note past the follow-up window, bad
ratings clustered on one agent or group, chats with a long
first response and a bad rating, long chats that were never
rated, and good ratings whose comment complains anyway. It
also reports per-agent and per-group CSAT and rating
response rate tables, so a support lead can see which
agents earn ratings, which agents collect the bad ones, and
where the unrated long chats pile up.

A bad rating is a customer asking for a second look. When
nobody follows up, that customer churns quietly and the
team never learns what went wrong. LiveChat reports CSAT
inside its own dashboard, but no free offline tool audits a
ratings export for overdue bad-rating follow-ups, bad
rating clusters, or good ratings that contradict their own
comment. This tool is that audit: it flags every problem
with a rule name and a severity, and never touches your
LiveChat account.

## Install

Requires Python 3.10 or newer. No dependencies beyond the
standard library.

```bash
pip install livechat-rating-doctor
```

Or run it straight from the source checkout:

```bash
python3 livechat_rating_doctor.py examples/sample.csv
```

## Input format

Export your chats from the Text inbox at
[text.com/app/inbox/chats](https://text.com/app/inbox/chats)
to get this file.

A CSV export with a header row. Columns used: `chat_id` (or
`id`, `chat`), `agent`, `group`, `started_at`,
`duration_seconds`, `rating`, `rating_comment`, `tags`,
`first_response_seconds`, and `followup_note`. Extra columns
are ignored, so a full ratings export works as-is. A UTF-8
BOM header is handled. Only `chat_id`, `agent`, and
`started_at` are required; the other columns are optional,
and the checks that need a missing column are skipped.

`group` also accepts `team` or `group_name`, `started_at`
also accepts `started`, `chat_started`, `start_date`,
`started_date`, or `date`, `duration_seconds` also accepts
`duration`, `duration_secs`, or `duration_sec`, `rating`
also accepts `rate`, `rating_comment` also accepts
`comment` or `rating_text`, `tags` also accepts `tag`,
`first_response_seconds` also accepts `first_response`,
`first_response_secs`, `first_response_sec`, or
`first_response_time`, and `followup_note` also accepts
`follow_up_note`, `followup`, `follow_up`, or
`followup_notes`.

Ratings are read as good, bad, or unrated. `positive` and
`negative` are accepted as synonyms for good and bad, and an
empty rating means the chat was never rated. Tags are
separated by semicolons, pipes, or commas.

Timestamps accept ISO 8601 with or without a timezone
(`2026-11-28 09:00`, `2026-11-28T09:00:00Z`,
`2026-11-28`), plus day/month/year and month/day/year
forms. A timestamp with no timezone is read as UTC.

```csv
chat_id,agent,group,started_at,duration_seconds,rating,rating_comment,tags,first_response_seconds,followup_note
L-101,Ana,Support,2026-11-28 09:00,900,bad,Agent was rude and unhelpful,billing,420,
L-102,Ben,Support,2026-11-28 10:00,300,bad,Terrible service,,120,
L-103,Cara,Billing,2026-11-29 09:00,1200,bad,Worst experience,refund,60,Called customer refund issued
L-104,Dan,Tech,2026-11-30 09:00,1800,unrated,,,90,
L-105,Ana,Support,2026-11-30 10:00,200,good,Great help thanks,,45,
```

## What it checks

Errors, the ones that mean an overdue follow-up or broken
data:

* `bad-rating-no-followup`: a bad rating older than
  `--followup-days` days (default 1) with no follow-up
  note. A bad rating exactly `--followup-days` old is not
  flagged; one day over is.
* `duplicate-chat-id`: the same chat id twice in the
  export.
* `malformed-row`: a row with the wrong number of fields.
  The row is skipped and reported, never a crash.
* `invalid-timestamp`: a start date that matches no known
  format. The row is still audited on the fields that did
  parse.
* `future-timestamp`: a start date after `--as-of` (default
  now).
* `missing-timestamp`: an empty `started_at`, so the chat
  has no start date to measure against.
* `invalid-duration`: a duration that is not a whole number
  of zero or more seconds, such as `three` or `-5`.
* `invalid-first-response`: a first response time that is
  not a whole number of zero or more seconds.
* `invalid-rating`: a rating that is not good, bad, or
  unrated, such as `maybe`.
* `missing-agent`: an empty `agent`, so the chat cannot be
  attributed to anyone.
* `first-response-after-end`: a first response time longer
  than the chat itself, which cannot have happened.

Warnings, patterns worth investigating:

* `bad-rating-cluster-agent`: an agent with at least
  `--cluster-min` bad ratings (default 3), so bad ratings
  are clustering on one person.
* `bad-rating-cluster-group`: a group with at least
  `--cluster-min` bad ratings.
* `slow-first-response-bad-rating`: a first response slower
  than `--slow-response` seconds (default 300) on a chat
  that was rated bad.
* `unrated-long-chat`: a chat longer than `--min-duration`
  seconds (default 600) that was never rated. A chat
  exactly `--min-duration` long is not flagged; one second
  over is.
* `good-rating-complaint-comment`: a chat rated good whose
  comment contains a complaint word such as terrible, awful,
  rude, unhelpful, worst, frustrated, never again, refund,
  or slow, so the rating and the comment disagree.

The summary reports the bad ratings with no follow-up, the
agent and group clusters, the slow first responses with bad
ratings, the unrated long chats, and the good ratings with
complaint comments, the average duration and first response,
the overall CSAT (the share of rated chats that are good)
and rating response rate (the share of chats rated at all),
and per-agent and per-group tables with chats, rated, good,
bad, unrated, CSAT percent, and response rate percent.

The text report also shows CSAT by start date, oldest first.
It uses the date as recorded in the export, skips chats with
missing or unreadable start dates, and shows `-` on days with
no rated chats. This table is not included in `--json`.

## Usage

```bash
python3 livechat_rating_doctor.py examples/sample.csv --as-of 2026-12-02
```

Captured output:

```
ERROR [invalid-timestamp] L-121: started_at 'not-a-date' is not a readable date
ERROR [future-timestamp] L-122: started_at 2026-12-05 09:00 is after the as-of date 2026-12-02 00:00
ERROR [duplicate-chat-id] L-101: chat id appears more than once in the export
ERROR [malformed-row] row 25: row has 6 fields but the header has 10, so the row was skipped
ERROR [invalid-duration] L-124: duration_seconds 'three' is not a whole number of zero or more seconds
ERROR [invalid-duration] L-125: duration_seconds '-5' is not a whole number of zero or more seconds
ERROR [invalid-rating] L-126: rating 'maybe' is not good, bad, or unrated
ERROR [invalid-first-response] L-127: first_response_seconds 'soon' is not a whole number of zero or more seconds
ERROR [first-response-after-end] L-128: first_response_seconds is 900 but the chat lasted only 300 seconds, so the first response cannot have come after the chat ended
ERROR [missing-timestamp] L-129: started_at is empty, so the chat has no start date to measure against
ERROR [missing-agent] L-130: agent is empty, so the chat cannot be attributed to anyone
ERROR [bad-rating-no-followup] L-101: bad rating is 3.6 days old with no follow-up note, past the 1 day follow-up window
WARNING [slow-first-response-bad-rating] L-101: first response took 420 seconds (over 300) and the chat was rated bad
ERROR [bad-rating-no-followup] L-102: bad rating is 3.6 days old with no follow-up note, past the 1 day follow-up window
WARNING [unrated-long-chat] L-104: chat lasted 1800 seconds (over 600) and was never rated, so a long conversation left no feedback
WARNING [good-rating-complaint-comment] L-106: chat was rated good but the comment says "terrible", so the rating and the comment disagree
WARNING [unrated-long-chat] L-107: chat lasted 700 seconds (over 600) and was never rated, so a long conversation left no feedback
WARNING [unrated-long-chat] L-109: chat lasted 601 seconds (over 600) and was never rated, so a long conversation left no feedback
WARNING [slow-first-response-bad-rating] L-110: first response took 400 seconds (over 300) and the chat was rated bad
WARNING [slow-first-response-bad-rating] L-113: first response took 500 seconds (over 300) and the chat was rated bad
ERROR [bad-rating-no-followup] L-116: bad rating is 4.6 days old with no follow-up note, past the 1 day follow-up window
ERROR [bad-rating-no-followup] L-117: bad rating is 4.6 days old with no follow-up note, past the 1 day follow-up window
ERROR [bad-rating-no-followup] L-118: bad rating is 5.6 days old with no follow-up note, past the 1 day follow-up window
WARNING [good-rating-complaint-comment] L-119: chat was rated good but the comment says "awful", "never again", so the rating and the comment disagree
ERROR [bad-rating-no-followup] L-120: bad rating is 6.6 days old with no follow-up note, past the 1 day follow-up window
ERROR [bad-rating-no-followup] L-132: bad rating is 1.0 days old with no follow-up note, past the 1 day follow-up window
WARNING [bad-rating-cluster-agent] agent:Ana: Ana collected 3 bad ratings, so bad ratings are clustering on one agent
WARNING [bad-rating-cluster-agent] agent:Ben: Ben collected 5 bad ratings, so bad ratings are clustering on one agent
WARNING [bad-rating-cluster-agent] agent:Cara: Cara collected 3 bad ratings, so bad ratings are clustering on one agent
WARNING [bad-rating-cluster-group] group:Billing: Billing collected 5 bad ratings, so bad ratings are clustering on one group
WARNING [bad-rating-cluster-group] group:Support: Support collected 7 bad ratings, so bad ratings are clustering on one group

Chats: 32, rated: 27, good: 14, bad: 13, unrated: 5, findings: 31, errors: 18, warnings: 13
Bad ratings with no follow-up: 7, agent clusters: 3, group clusters: 2, slow first response with bad rating: 3
Unrated long chats: 3, good ratings with complaint comments: 2
Average duration: 445.7 seconds, average first response: 127.1 seconds
CSAT: 51.9% good of rated chats, rating response rate: 84.4% of chats rated

Per-agent summary:
agent        chats rated good  bad unrated  csat%  resp%
(no agent)       1     1    1    0       0  100.0  100.0
Ana              8     6    3    3       2   50.0   75.0
Ben              9     9    4    5       0   44.4  100.0
Cara             7     6    3    3       1   50.0   85.7
Dan              7     5    3    2       2   60.0   71.4

Per-group summary:
group        chats rated good  bad unrated  csat%  resp%
Billing          6     5    0    5       1    0.0   83.3
Support         21    19   12    7       2   63.2   90.5
Tech             5     3    2    1       2   66.7   60.0

Per-day summary:
date       chats rated good  csat%
2026-11-25     1     1    0    0.0
2026-11-26     2     2    1   50.0
2026-11-27     2     2    0    0.0
2026-11-28     3     3    1   33.3
2026-11-29     1     1    0    0.0
2026-11-30    12     8    7   87.5
2026-12-01     8     7    2   28.6
2026-12-05     1     1    1  100.0
```

The sample has 33 rows; the malformed row 25 is skipped, so
32 chats are audited. The headline numbers are 7 bad ratings
with no follow-up, 3 agent clusters, 2 group clusters, 3 slow
first responses with bad ratings, 3 unrated long chats, and 2
good ratings with complaint comments. The worst chat is
L-101: bad, 3.6 days old with no follow-up note, and a 420
second first response. The Billing group has a CSAT of 0.0
percent, 0 good ratings of 5 rated chats, and Ben has the
lowest agent CSAT at 44.4 percent. Boundary cases in the
file: L-131 is a bad rating exactly 1 day old and is not
flagged, while L-132 is 1 hour over the window and is
flagged; L-108 is an unrated chat of exactly 600 seconds and
is not flagged, while L-109 at 601 seconds is; and L-110 is
a bad rating with no note but only 0.6 days old, inside the
window, so it is not flagged for follow-up (it is flagged
for its slow first response instead).

Use it as a CI gate: `--check` exits 1 when any error is
found, and 0 otherwise. On the sample above it exits 1:

```bash
python3 livechat_rating_doctor.py examples/sample.csv --as-of 2026-12-02 --check
```

On `examples/clean.csv`, three clean chats, it exits 0 at
the default now (the file uses 2026-11-30 and 2026-12-01
dates, so nothing is in the future and the one bad rating
carries a follow-up note):

```
Chats: 3, rated: 2, good: 1, bad: 1, unrated: 1, findings: 0, errors: 0, warnings: 0
Bad ratings with no follow-up: 0, agent clusters: 0, group clusters: 0, slow first response with bad rating: 0
Unrated long chats: 0, good ratings with complaint comments: 0
Average duration: 440.0 seconds, average first response: 45.0 seconds
CSAT: 50.0% good of rated chats, rating response rate: 66.7% of chats rated

Per-agent summary:
agent        chats rated good  bad unrated  csat%  resp%
Ana              1     1    1    0       0  100.0  100.0
Ben              1     0    0    0       1      -    0.0
Cara             1     1    0    1       0    0.0  100.0

Per-group summary:
group        chats rated good  bad unrated  csat%  resp%
Billing          1     1    0    1       0    0.0  100.0
Support          2     1    1    0       1  100.0   50.0

Per-day summary:
date       chats rated good  csat%
2026-11-30     2     1    1  100.0
2026-12-01     1     1    0    0.0

Ratings are clean.
```

With `--strict`, `--check` also fails on warnings.
`examples/warnings-only.csv` has one unrated long chat, one
good rating with a complaint comment, and one slow first
response with a bad rating, so it passes `--check` (exit 0)
and fails `--check --strict` (exit 1):

```bash
python3 livechat_rating_doctor.py examples/warnings-only.csv --as-of 2026-12-02 --check --strict
```

Captured output:

```
WARNING [unrated-long-chat] W-301: chat lasted 700 seconds (over 600) and was never rated, so a long conversation left no feedback
WARNING [good-rating-complaint-comment] W-302: chat was rated good but the comment says "terrible", so the rating and the comment disagree
WARNING [slow-first-response-bad-rating] W-303: first response took 400 seconds (over 300) and the chat was rated bad

Chats: 3, rated: 2, good: 1, bad: 1, unrated: 1, findings: 3, errors: 0, warnings: 3
Bad ratings with no follow-up: 0, agent clusters: 0, group clusters: 0, slow first response with bad rating: 1
Unrated long chats: 1, good ratings with complaint comments: 1
Average duration: 500.0 seconds, average first response: 168.3 seconds
CSAT: 50.0% good of rated chats, rating response rate: 66.7% of chats rated

Per-agent summary:
agent        chats rated good  bad unrated  csat%  resp%
Ana              1     0    0    0       1      -    0.0
Ben              1     1    1    0       0  100.0  100.0
Cara             1     1    0    1       0    0.0  100.0

Per-group summary:
group        chats rated good  bad unrated  csat%  resp%
Billing          1     1    1    0       0  100.0  100.0
Support          1     0    0    0       1      -    0.0
Tech             1     1    0    1       0    0.0  100.0

Per-day summary:
date       chats rated good  csat%
2026-11-30     3     2    1   50.0
```

With a 7 day follow-up window the overdue follow-ups clear:

```bash
python3 livechat_rating_doctor.py examples/sample.csv --as-of 2026-12-02 --followup-days 7
```

That takes the sample to 24 findings, 11 errors, and 0 bad
ratings with no follow-up. With a zero day window every bad
rating without a note is overdue at once:

```bash
python3 livechat_rating_doctor.py examples/sample.csv --as-of 2026-12-02 --followup-days 0
```

That takes the sample to 36 findings, 23 errors, and 12 bad
ratings with no follow-up. A longer unrated threshold leaves
only the longest silence:

```bash
python3 livechat_rating_doctor.py examples/sample.csv --as-of 2026-12-02 --min-duration 1200
```

That leaves 29 findings, 18 errors, and 1 unrated long
chat, L-104 at 1800 seconds. A higher cluster threshold
leaves only Ben:

```bash
python3 livechat_rating_doctor.py examples/sample.csv --as-of 2026-12-02 --cluster-min 5
```

That leaves 29 findings, 18 errors, and 1 agent cluster,
Ben with 5 bad ratings. A stricter slow response threshold
catches more bad chats:

```bash
python3 livechat_rating_doctor.py examples/sample.csv --as-of 2026-12-02 --slow-response 60
```

That takes the sample to 34 findings and 6 slow first
responses with bad ratings.

`--json` emits the summary, the per-agent and per-group
tables, and the findings as JSON, and `--out` writes the
report to a file.

## Options

| Flag | Meaning |
| --- | --- |
| `--followup-days` | A bad rating older than this many days with no follow-up note is overdue (default: 1) |
| `--min-duration` | An unrated chat longer than this many seconds is flagged (default: 600) |
| `--slow-response` | A first response slower than this many seconds counts as slow (default: 300) |
| `--cluster-min` | An agent or group with at least this many bad ratings counts as a cluster (default: 3) |
| `--as-of` | Date to compare timestamps against, for example 2026-12-02 (default: now) |
| `--json` | Emit JSON instead of text |
| `--check` | Exit 1 if any error is found |
| `--strict` | With --check, also exit 1 on warnings |
| `--out` | Write the report to a file |

## Edge cases

* A row with too many or too few fields is a malformed-row
  error and is skipped; the rest of the file is still
  audited.
* A bad timestamp is an invalid-timestamp error, and the row
  is still audited on the fields that did parse, so one bad
  date never hides the other problems on the chat.
* A bad rating with an unreadable start date cannot be aged,
  so the follow-up check is skipped for that chat rather
  than guessing.
* A bad rating with a follow-up note is never flagged, no
  matter how old it is. Empty, `no`, `false`, `none`, `n/a`,
  and `-` all count as no note.
* A chat with an invalid rating is reported and excluded
  from the CSAT and response rate math; an empty rating is
  read as unrated.
* A chat with an invalid or negative duration is reported
  and excluded from the duration averages; an empty duration
  is skipped silently.
* A chat with an empty agent is reported as a missing-agent
  error and appears as `(no agent)` in the per-agent table,
  so it still counts somewhere.
* A first response exactly at the `--slow-response`
  threshold is not slow; one second over is. An unrated chat
  exactly at `--min-duration` is not flagged; one second
  over is. A bad rating exactly `--followup-days` old is not
  overdue; one day over is.
* The complaint comment check is a keyword heuristic, not
  sentiment analysis: it matches words such as terrible,
  awful, rude, unhelpful, worst, frustrated, never again,
  refund, and slow, case-insensitive.
* A blank line in the file is skipped silently.
* `--as-of` makes runs reproducible: without it, the
  future-timestamp and follow-up age checks compare against
  the current time.

## Tests

```bash
python3 -m unittest discover -s tests -v
```

117 tests, all passing: timestamp parsing, seconds and
rating parsing, complaint word matching, header aliases and
BOM handling, malformed rows, duplicate ids, invalid and
future timestamps, missing timestamps and agents, invalid
durations, first responses, and ratings, first response
after end, follow-up window boundaries and the
--followup-days flag, slow first response boundaries and
the --slow-response flag, unrated duration boundaries and
the --min-duration flag, good rating complaint comments,
agent and group clusters and the --cluster-min flag, sample,
clean, and warnings-only summary counts, per-agent and
per-group CSAT and response rate math, daily CSAT, flag variants, text
and JSON output, `--check` and `--strict` exit codes,
`--out` file output, and CLI error exits. The same 117
tests pass under pytest.

## License

MIT. See [LICENSE](LICENSE).
