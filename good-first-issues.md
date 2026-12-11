# Good first issues

Seeded issues for new contributors. File each one on GitHub with
the `good first issue` and `help wanted` labels.

## 1. Add a longest unrated chats table

Title: List the five longest unrated chats

Description: After the per-group summary, print a short table
of the five unrated chats with the longest durations (chat id,
agent, duration in seconds), so a support lead can chase the
longest conversations that left no feedback first without
sorting the export by hand. Ties break by chat id. Chats with
no known duration are skipped.

Difficulty: Easy

Acceptance criteria: the table appears in text output with
the correct top five for the sample file (L-104 with 1800
seconds, L-107 with 700, L-109 with 601, L-108 with 600,
L-126 with 300); JSON output is unchanged; a test checks the
table rows.

## 2. Add a per-day CSAT table

Title: Show CSAT by day

Description: After the per-group summary, print a short table
of one row per start date (date, chats, rated, good, CSAT
percent), so a support lead can see which days the ratings
fell apart. Chats with no readable start date are skipped.
Days sort oldest first. CSAT is `-` on a day with no rated
chats.

Difficulty: Easy

Acceptance criteria: the sample per-day table shows
2026-11-25 with 1 chat and 0.0 percent CSAT, 2026-11-26
with 2 chats and 50.0 percent, 2026-11-27 with 2 chats and
0.0 percent, 2026-11-28 with 3 chats and 33.3 percent,
2026-11-29 with 1 chat and 0.0 percent, 2026-11-30 with 12
chats and 87.5 percent, 2026-12-01 with 8 chats and 28.6
percent, and 2026-12-05 with 1 chat and 100.0 percent;
JSON output is unchanged; a test checks the table rows.

## 3. Report the oldest unanswered bad rating

Title: Show the oldest bad rating with no follow-up

Description: Add one line to the summary: the oldest bad
rating that still has no follow-up note, as a chat id and an
age in days with one decimal, or `-` when every bad rating
has a note. A support lead should see the stalest unhappy
customer at a glance instead of hunting through the
findings. The JSON summary gains the same `oldest_bad_no_followup`
field as an object with `chat` and `age_days`, or null.

Difficulty: Easy

Acceptance criteria: the sample summary shows L-120 at 6.6
days; the JSON field carries the same chat and age; a test
checks both; the clean file shows `-` and null.

## 4. Flag agents below a CSAT threshold

Title: Add a --min-csat flag for low agent CSAT

Description: The per-agent table already shows CSAT, but
nothing flags a low one. Add a --min-csat flag that takes a
CSAT percent, default 50.0, and warn with a
`low-agent-csat` finding for every agent whose CSAT is below
it. Agents with no rated chats are skipped, since they have
no CSAT to judge. The summary gains a `low_agent_csat`
count.

Difficulty: Easy

Acceptance criteria: with the default the sample flags Ben
only (44.4 percent); with --min-csat 60 it flags Ana, Ben,
and Cara (50.0, 44.4, and 50.0 percent) but not Dan (60.0
percent); the summary shows the matching count; a test
covers both cases; README documents the flag.
