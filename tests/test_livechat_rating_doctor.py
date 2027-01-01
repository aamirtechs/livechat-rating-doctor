"""Tests for livechat-rating-doctor."""

import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import livechat_rating_doctor as lrd

EXAMPLES = os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), "examples")

AS_OF = datetime(2026, 12, 2, tzinfo=timezone.utc)

HEADER = ("chat_id,agent,group,started_at,duration_seconds,rating,"
          "rating_comment,tags,first_response_seconds,followup_note\n")


def write_csv(content):
    """Write content to a temp CSV file and return its path."""
    handle = tempfile.NamedTemporaryFile(
        "w", suffix=".csv", delete=False, encoding="utf-8")
    handle.write(content)
    handle.close()
    return handle.name


def row(chat_id="L-1", agent="Ana", group="Support",
        started="2026-12-01 09:00", duration="300", rating="good",
        comment="", tags="", first_response="60", note=""):
    """Build one CSV row with the standard columns."""
    return ",".join([chat_id, agent, group, started, duration,
                     rating, comment, tags, first_response,
                     note]) + "\n"


def parse(content, as_of=AS_OF):
    """Parse CSV content and return (chats, findings)."""
    return lrd.parse_csv(write_csv(content), as_of)


def audit(content, as_of=AS_OF, **kwargs):
    """Parse CSV content and audit it, returning all findings."""
    chats, findings = parse(content, as_of=as_of)
    findings.extend(lrd.audit(chats, as_of=as_of, **kwargs))
    return chats, findings


def rules(findings):
    """Return the sorted rule names of a findings list."""
    return sorted(item.rule for item in findings)


def by_rule(findings, rule):
    """Return the findings with the given rule name."""
    return [item for item in findings if item.rule == rule]


class TestParseTimestamp(unittest.TestCase):
    """Timestamp parsing accepts the export formats."""

    def test_iso_with_time(self):
        self.assertEqual(
            lrd.parse_timestamp("2026-11-30 09:00"),
            datetime(2026, 11, 30, 9, 0, tzinfo=timezone.utc))

    def test_iso_with_t(self):
        self.assertEqual(
            lrd.parse_timestamp("2026-11-30T09:00:00"),
            datetime(2026, 11, 30, 9, 0, tzinfo=timezone.utc))

    def test_iso_with_z(self):
        self.assertEqual(
            lrd.parse_timestamp("2026-11-30T09:00:00Z"),
            datetime(2026, 11, 30, 9, 0, tzinfo=timezone.utc))

    def test_date_only(self):
        self.assertEqual(
            lrd.parse_timestamp("2026-11-30"),
            datetime(2026, 11, 30, tzinfo=timezone.utc))

    def test_day_month_year(self):
        self.assertEqual(
            lrd.parse_timestamp("30/11/2026 09:00"),
            datetime(2026, 11, 30, 9, 0, tzinfo=timezone.utc))

    def test_month_day_year(self):
        self.assertEqual(
            lrd.parse_timestamp("11/30/2026 09:00"),
            datetime(2026, 11, 30, 9, 0, tzinfo=timezone.utc))

    def test_empty_returns_none(self):
        self.assertIsNone(lrd.parse_timestamp(""))
        self.assertIsNone(lrd.parse_timestamp(None))

    def test_garbage_returns_none(self):
        self.assertIsNone(lrd.parse_timestamp("not-a-date"))
        self.assertIsNone(lrd.parse_timestamp("2026-13-40"))


class TestParseSeconds(unittest.TestCase):
    """Seconds parsing accepts whole numbers and rejects junk."""

    def test_plain_int(self):
        self.assertEqual(lrd.parse_seconds("600"), 600)

    def test_whole_decimal(self):
        self.assertEqual(lrd.parse_seconds("600.0"), 600)

    def test_empty_returns_none(self):
        self.assertIsNone(lrd.parse_seconds(""))
        self.assertIsNone(lrd.parse_seconds(None))

    def test_fraction_rejected(self):
        self.assertIsNone(lrd.parse_seconds("600.5"))

    def test_text_rejected(self):
        self.assertIsNone(lrd.parse_seconds("three"))

    def test_negative_parses(self):
        self.assertEqual(lrd.parse_seconds("-5"), -5)


class TestParseRating(unittest.TestCase):
    """Rating parsing normalises the LiveChat values."""

    def test_good(self):
        self.assertEqual(lrd.parse_rating("good"), "good")
        self.assertEqual(lrd.parse_rating("Good"), "good")
        self.assertEqual(lrd.parse_rating("positive"), "good")

    def test_bad(self):
        self.assertEqual(lrd.parse_rating("bad"), "bad")
        self.assertEqual(lrd.parse_rating("BAD"), "bad")
        self.assertEqual(lrd.parse_rating("negative"), "bad")

    def test_unrated(self):
        self.assertEqual(lrd.parse_rating("unrated"), "unrated")
        self.assertEqual(lrd.parse_rating(""), "unrated")
        self.assertEqual(lrd.parse_rating(None), "unrated")

    def test_invalid(self):
        self.assertIsNone(lrd.parse_rating("maybe"))
        self.assertIsNone(lrd.parse_rating("5"))


class TestComplaintWords(unittest.TestCase):
    """Complaint word matching is case-insensitive."""

    def test_word_found(self):
        self.assertEqual(
            lrd.complaint_words_found("The agent was RUDE"),
            ["rude"])

    def test_phrase_found(self):
        self.assertIn("never again",
                      lrd.complaint_words_found("Never again!"))

    def test_no_words(self):
        self.assertEqual(
            lrd.complaint_words_found("Great help thanks"), [])

    def test_empty_comment(self):
        self.assertEqual(lrd.complaint_words_found(""), [])


class TestParseCsv(unittest.TestCase):
    """CSV parsing handles headers, aliases, and bad data."""

    def test_basic_row(self):
        chats, findings = parse(HEADER + row())
        self.assertEqual(findings, [])
        self.assertEqual(len(chats), 1)
        chat = chats[0]
        self.assertEqual(chat["id"], "L-1")
        self.assertEqual(chat["agent"], "Ana")
        self.assertEqual(chat["group"], "Support")
        self.assertEqual(chat["duration_seconds"], 300)
        self.assertEqual(chat["rating"], "good")
        self.assertEqual(chat["first_response_seconds"], 60)

    def test_header_aliases(self):
        content = ("id,agent_name,team,started,duration,rate,"
                   "comment,tag,first_response,follow_up_note\n"
                   + "L-1,Ana,Support,2026-12-01 09:00,300,bad,"
                   "Rude,,60,\n")
        chats, findings = parse(content)
        self.assertEqual(findings, [])
        self.assertEqual(chats[0]["rating"], "bad")
        self.assertEqual(chats[0]["group"], "Support")

    def test_bom_header(self):
        chats, findings = parse("\ufeff" + HEADER + row())
        self.assertEqual(findings, [])
        self.assertEqual(len(chats), 1)

    def test_extra_columns_ignored(self):
        content = HEADER.replace(
            "followup_note\n", "followup_note,extra\n")
        content += row()[:-1] + ",x\n"
        chats, findings = parse(content)
        self.assertEqual(findings, [])
        self.assertEqual(len(chats), 1)

    def test_missing_id_column(self):
        content = HEADER.replace("chat_id,", "", 1) + row()
        with self.assertRaises(ValueError):
            parse(content)

    def test_missing_agent_column(self):
        content = HEADER.replace("agent,", "", 1) + row()
        with self.assertRaises(ValueError):
            parse(content)

    def test_missing_started_column(self):
        content = HEADER.replace("started_at,", "", 1) + row()
        with self.assertRaises(ValueError):
            parse(content)

    def test_empty_file(self):
        with self.assertRaises(ValueError):
            parse("")

    def test_missing_file(self):
        with self.assertRaises(ValueError):
            lrd.parse_csv("/nonexistent/ratings.csv", AS_OF)

    def test_blank_lines_skipped(self):
        chats, findings = parse(HEADER + "\n" + row() + "\n")
        self.assertEqual(findings, [])
        self.assertEqual(len(chats), 1)

    def test_malformed_row(self):
        chats, findings = parse(HEADER + row() + "L-2,Ana\n")
        self.assertEqual(len(chats), 1)
        self.assertEqual(rules(findings), ["malformed-row"])
        self.assertEqual(findings[0].severity, "error")

    def test_duplicate_chat_id(self):
        chats, findings = parse(HEADER + row("L-1") + row("L-1"))
        self.assertEqual(len(chats), 2)
        self.assertEqual(rules(findings), ["duplicate-chat-id"])

    def test_invalid_timestamp(self):
        chats, findings = parse(HEADER + row(started="not-a-date"))
        self.assertEqual(rules(findings), ["invalid-timestamp"])
        self.assertIsNone(chats[0]["started_at"])

    def test_future_timestamp(self):
        chats, findings = parse(
            HEADER + row(started="2026-12-05 09:00"))
        self.assertEqual(rules(findings), ["future-timestamp"])

    def test_missing_timestamp(self):
        chats, findings = parse(HEADER + row(started=""))
        self.assertEqual(rules(findings), ["missing-timestamp"])

    def test_invalid_duration(self):
        chats, findings = parse(HEADER + row(duration="three"))
        self.assertEqual(rules(findings), ["invalid-duration"])
        self.assertIsNone(chats[0]["duration_seconds"])

    def test_negative_duration(self):
        chats, findings = parse(HEADER + row(duration="-5"))
        self.assertEqual(rules(findings), ["invalid-duration"])

    def test_empty_duration_is_none(self):
        chats, findings = parse(HEADER + row(duration=""))
        self.assertEqual(findings, [])
        self.assertIsNone(chats[0]["duration_seconds"])

    def test_invalid_first_response(self):
        chats, findings = parse(
            HEADER + row(first_response="soon"))
        self.assertEqual(rules(findings), ["invalid-first-response"])

    def test_negative_first_response(self):
        chats, findings = parse(
            HEADER + row(first_response="-10"))
        self.assertEqual(rules(findings), ["invalid-first-response"])

    def test_invalid_rating(self):
        chats, findings = parse(HEADER + row(rating="maybe"))
        self.assertEqual(rules(findings), ["invalid-rating"])

    def test_empty_rating_is_unrated(self):
        chats, findings = parse(HEADER + row(rating=""))
        self.assertEqual(findings, [])
        self.assertEqual(chats[0]["rating"], "unrated")

    def test_missing_agent(self):
        chats, findings = parse(HEADER + row(agent=""))
        self.assertEqual(rules(findings), ["missing-agent"])

    def test_first_response_after_end(self):
        chats, findings = parse(
            HEADER + row(duration="300", first_response="900"))
        self.assertEqual(rules(findings),
                         ["first-response-after-end"])

    def test_first_response_equal_to_duration_ok(self):
        chats, findings = parse(
            HEADER + row(duration="300", first_response="300"))
        self.assertEqual(findings, [])

    def test_tags_parsed(self):
        chats, findings = parse(
            HEADER + row(tags="billing;refund"))
        self.assertEqual(chats[0]["tags"], ["billing", "refund"])


class TestBadRatingFollowup(unittest.TestCase):
    """Bad ratings need a follow-up note inside the window."""

    def test_old_bad_no_note_flagged(self):
        chats, findings = audit(
            HEADER + row(started="2026-11-28 09:00", rating="bad"))
        self.assertEqual(rules(findings),
                         ["bad-rating-no-followup"])

    def test_exactly_followup_days_not_flagged(self):
        chats, findings = audit(
            HEADER + row(started="2026-12-01 00:00", rating="bad"))
        self.assertEqual(findings, [])

    def test_one_day_over_flagged(self):
        chats, findings = audit(
            HEADER + row(started="2026-11-30 00:00", rating="bad"))
        self.assertEqual(rules(findings),
                         ["bad-rating-no-followup"])

    def test_one_hour_over_flagged(self):
        chats, findings = audit(
            HEADER + row(started="2026-11-30 23:00", rating="bad"))
        self.assertEqual(rules(findings),
                         ["bad-rating-no-followup"])

    def test_note_present_not_flagged(self):
        chats, findings = audit(
            HEADER + row(started="2026-11-20 09:00", rating="bad",
                         note="Called customer"))
        self.assertEqual(findings, [])

    def test_no_note_values_count_as_no_note(self):
        for value in ("no", "none", "n/a", "-"):
            chats, findings = audit(
                HEADER + row(started="2026-11-28 09:00",
                             rating="bad", note=value))
            self.assertEqual(rules(findings),
                             ["bad-rating-no-followup"],
                             "note value %r should count as no note"
                             % value)

    def test_good_rating_never_flagged(self):
        chats, findings = audit(
            HEADER + row(started="2026-11-20 09:00", rating="good"))
        self.assertEqual(findings, [])

    def test_unrated_never_flagged(self):
        chats, findings = audit(
            HEADER + row(started="2026-11-20 09:00",
                         rating="unrated", duration="300"))
        self.assertEqual(findings, [])

    def test_unparseable_started_not_flagged(self):
        chats, findings = audit(
            HEADER + row(started="not-a-date", rating="bad"))
        self.assertEqual(rules(findings), ["invalid-timestamp"])

    def test_followup_days_flag(self):
        chats, findings = audit(
            HEADER + row(started="2026-11-28 09:00", rating="bad"),
            followup_days=7)
        self.assertEqual(findings, [])

    def test_followup_days_zero(self):
        chats, findings = audit(
            HEADER + row(started="2026-12-01 09:00", rating="bad"),
            followup_days=0)
        self.assertEqual(rules(findings),
                         ["bad-rating-no-followup"])

    def test_age_in_message(self):
        chats, findings = audit(
            HEADER + row(started="2026-11-28 09:00", rating="bad"))
        self.assertIn("3.6 days old", findings[0].message)


class TestSlowFirstResponse(unittest.TestCase):
    """Slow first response plus a bad rating is a warning."""

    def test_slow_and_bad_flagged(self):
        chats, findings = audit(
            HEADER + row(rating="bad", duration="1200",
                         first_response="400"))
        self.assertEqual(rules(findings),
                         ["slow-first-response-bad-rating"])

    def test_exactly_slow_threshold_not_flagged(self):
        chats, findings = audit(
            HEADER + row(rating="bad", first_response="300"))
        self.assertEqual(findings, [])

    def test_one_second_over_flagged(self):
        chats, findings = audit(
            HEADER + row(rating="bad", duration="1200",
                         first_response="301"))
        self.assertEqual(rules(findings),
                         ["slow-first-response-bad-rating"])

    def test_slow_and_good_not_flagged(self):
        chats, findings = audit(
            HEADER + row(rating="good", first_response="900",
                         duration="1200"))
        self.assertEqual(findings, [])

    def test_slow_and_unrated_not_flagged(self):
        chats, findings = audit(
            HEADER + row(rating="unrated", first_response="400",
                         duration="500"))
        self.assertEqual(findings, [])

    def test_slow_response_flag(self):
        chats, findings = audit(
            HEADER + row(rating="bad", duration="1200",
                         first_response="400"),
            slow_response=600)
        self.assertEqual(findings, [])


class TestUnratedLongChat(unittest.TestCase):
    """Long chats that were never rated are warnings."""

    def test_long_unrated_flagged(self):
        chats, findings = audit(
            HEADER + row(rating="unrated", duration="601",
                         first_response="30"))
        self.assertEqual(rules(findings), ["unrated-long-chat"])

    def test_exactly_min_duration_not_flagged(self):
        chats, findings = audit(
            HEADER + row(rating="unrated", duration="600",
                         first_response="30"))
        self.assertEqual(findings, [])

    def test_one_second_over_flagged(self):
        chats, findings = audit(
            HEADER + row(rating="unrated", duration="601",
                         first_response="30"))
        self.assertEqual(rules(findings), ["unrated-long-chat"])

    def test_one_second_under_not_flagged(self):
        chats, findings = audit(
            HEADER + row(rating="unrated", duration="599",
                         first_response="30"))
        self.assertEqual(findings, [])

    def test_long_rated_not_flagged(self):
        chats, findings = audit(
            HEADER + row(rating="good", duration="1800",
                         first_response="30"))
        self.assertEqual(findings, [])

    def test_min_duration_flag(self):
        chats, findings = audit(
            HEADER + row(rating="unrated", duration="700",
                         first_response="30"),
            min_duration=1200)
        self.assertEqual(findings, [])

    def test_unknown_duration_not_flagged(self):
        chats, findings = audit(
            HEADER + row(rating="unrated", duration="",
                         first_response="30"))
        self.assertEqual(findings, [])


class TestGoodRatingComplaint(unittest.TestCase):
    """A good rating with a complaint comment disagrees."""

    def test_complaint_word_flagged(self):
        chats, findings = audit(
            HEADER + row(rating="good",
                         comment="Terrible wait but agent was nice"))
        self.assertEqual(rules(findings),
                         ["good-rating-complaint-comment"])

    def test_case_insensitive(self):
        chats, findings = audit(
            HEADER + row(rating="good", comment="RUDE agent"))
        self.assertEqual(rules(findings),
                         ["good-rating-complaint-comment"])

    def test_clean_comment_not_flagged(self):
        chats, findings = audit(
            HEADER + row(rating="good", comment="Great help thanks"))
        self.assertEqual(findings, [])

    def test_empty_comment_not_flagged(self):
        chats, findings = audit(HEADER + row(rating="good"))
        self.assertEqual(findings, [])

    def test_bad_rating_comment_not_flagged(self):
        chats, findings = audit(
            HEADER + row(started="2026-12-01 09:00", rating="bad",
                         comment="Terrible service"))
        self.assertEqual(findings, [])

    def test_unrated_comment_not_flagged(self):
        chats, findings = audit(
            HEADER + row(rating="unrated", duration="300",
                         comment="Terrible service"))
        self.assertEqual(findings, [])

    def test_multiple_words_listed(self):
        chats, findings = audit(
            HEADER + row(rating="good",
                         comment="Never again awful service"))
        self.assertEqual(len(findings), 1)
        self.assertIn('"awful"', findings[0].message)
        self.assertIn('"never again"', findings[0].message)


class TestClusters(unittest.TestCase):
    """Bad ratings clustering on one agent or group warn."""

    def cluster_content(self, agents):
        content = HEADER
        groups = ["Support", "Billing", "Tech"]
        for index, agent in enumerate(agents):
            content += row(chat_id="L-%d" % (index + 1), agent=agent,
                           group=groups[index % len(groups)],
                           started="2026-12-01 09:00", rating="bad",
                           note="Followed up")
        return content

    def test_three_bad_same_agent_clusters(self):
        chats, findings = audit(self.cluster_content(
            ["Ana", "Ana", "Ana"]))
        self.assertEqual(rules(findings),
                         ["bad-rating-cluster-agent"])

    def test_two_bad_same_agent_no_cluster(self):
        chats, findings = audit(self.cluster_content(
            ["Ana", "Ana"]))
        self.assertEqual(findings, [])

    def test_bad_spread_across_agents_no_cluster(self):
        chats, findings = audit(self.cluster_content(
            ["Ana", "Ben", "Cara"]))
        self.assertEqual(findings, [])

    def test_cluster_min_flag(self):
        chats, findings = audit(self.cluster_content(
            ["Ana", "Ana", "Ana"]), cluster_min=5)
        self.assertEqual(findings, [])

    def test_group_cluster(self):
        content = HEADER
        for index in range(3):
            content += row(chat_id="L-%d" % (index + 1),
                           agent=["Ana", "Ben", "Cara"][index],
                           group="Billing",
                           started="2026-12-01 09:00", rating="bad",
                           note="Followed up")
        chats, findings = audit(content)
        self.assertEqual(rules(findings),
                         ["bad-rating-cluster-group"])

    def test_cluster_finding_names_agent(self):
        chats, findings = audit(self.cluster_content(
            ["Ana", "Ana", "Ana"]))
        self.assertEqual(findings[0].chat, "agent:Ana")
        self.assertEqual(findings[0].severity, "warning")

    def test_good_ratings_do_not_cluster(self):
        content = HEADER
        for index in range(3):
            content += row(chat_id="L-%d" % (index + 1), agent="Ana",
                           started="2026-12-01 09:00", rating="good")
        chats, findings = audit(content)
        self.assertEqual(findings, [])


class TestSummarize(unittest.TestCase):
    """Summary counts and tables match the parsed chats."""

    def summarize(self, content, as_of=AS_OF, **kwargs):
        chats, findings = parse(content, as_of=as_of)
        findings.extend(lrd.audit(chats, as_of=as_of, **kwargs))
        return lrd.summarize(chats, findings, as_of)

    def test_sample_counts(self):
        path = os.path.join(EXAMPLES, "sample.csv")
        chats, findings = lrd.parse_csv(path, AS_OF)
        findings.extend(lrd.audit(chats, as_of=AS_OF))
        summary = lrd.summarize(chats, findings, AS_OF)
        self.assertEqual(summary["chats"], 32)
        self.assertEqual(summary["rated"], 27)
        self.assertEqual(summary["good"], 14)
        self.assertEqual(summary["bad"], 13)
        self.assertEqual(summary["unrated"], 5)
        self.assertEqual(summary["findings"], 31)
        self.assertEqual(summary["errors"], 18)
        self.assertEqual(summary["warnings"], 13)
        self.assertEqual(summary["bad_no_followup"], 7)
        self.assertEqual(summary["agent_clusters"], 3)
        self.assertEqual(summary["group_clusters"], 2)
        self.assertEqual(summary["slow_bad"], 3)
        self.assertEqual(summary["unrated_long"], 3)
        self.assertEqual(summary["good_complaint"], 2)
        self.assertEqual(summary["csat_pct"], 51.9)
        self.assertEqual(summary["response_rate_pct"], 84.4)

    def test_sample_per_agent(self):
        summary = self.summarize(
            open(os.path.join(EXAMPLES, "sample.csv")).read())
        table = {item["agent"]: item
                 for item in summary["per_agent"]}
        self.assertEqual(table["Ana"]["chats"], 8)
        self.assertEqual(table["Ana"]["csat_pct"], 50.0)
        self.assertEqual(table["Ana"]["response_rate_pct"], 75.0)
        self.assertEqual(table["Ben"]["csat_pct"], 44.4)
        self.assertEqual(table["Ben"]["response_rate_pct"], 100.0)
        self.assertEqual(table["Cara"]["csat_pct"], 50.0)
        self.assertEqual(table["Cara"]["response_rate_pct"], 85.7)
        self.assertEqual(table["Dan"]["csat_pct"], 60.0)
        self.assertEqual(table["Dan"]["response_rate_pct"], 71.4)

    def test_sample_per_group(self):
        summary = self.summarize(
            open(os.path.join(EXAMPLES, "sample.csv")).read())
        table = {item["group"]: item
                 for item in summary["per_group"]}
        self.assertEqual(table["Billing"]["csat_pct"], 0.0)
        self.assertEqual(table["Billing"]["bad"], 5)
        self.assertEqual(table["Support"]["csat_pct"], 63.2)
        self.assertEqual(table["Tech"]["response_rate_pct"], 60.0)

    def test_clean_counts(self):
        summary = self.summarize(
            open(os.path.join(EXAMPLES, "clean.csv")).read())
        self.assertEqual(summary["chats"], 3)
        self.assertEqual(summary["findings"], 0)
        self.assertEqual(summary["errors"], 0)
        self.assertEqual(summary["warnings"], 0)
        self.assertEqual(summary["csat_pct"], 50.0)
        self.assertEqual(summary["response_rate_pct"], 66.7)

    def test_warnings_only_counts(self):
        summary = self.summarize(
            open(os.path.join(EXAMPLES, "warnings-only.csv")).read())
        self.assertEqual(summary["chats"], 3)
        self.assertEqual(summary["findings"], 3)
        self.assertEqual(summary["errors"], 0)
        self.assertEqual(summary["warnings"], 3)

    def test_csat_math(self):
        content = HEADER
        content += row("L-1", rating="good")
        content += row("L-2", rating="good")
        content += row("L-3", rating="bad", note="Followed up")
        content += row("L-4", rating="unrated", duration="100")
        summary = self.summarize(content)
        self.assertEqual(summary["csat_pct"], 66.7)
        self.assertEqual(summary["response_rate_pct"], 75.0)
        table = {item["agent"]: item
                 for item in summary["per_agent"]}
        self.assertEqual(table["Ana"]["csat_pct"], 66.7)
        self.assertEqual(table["Ana"]["response_rate_pct"], 75.0)

    def test_csat_none_when_nothing_rated(self):
        content = HEADER + row(rating="unrated", duration="100")
        summary = self.summarize(content)
        self.assertIsNone(summary["csat_pct"])
        table = summary["per_agent"][0]
        self.assertIsNone(table["csat_pct"])
        self.assertEqual(table["response_rate_pct"], 0.0)

    def test_invalid_rating_excluded_from_csat(self):
        content = HEADER
        content += row("L-1", rating="good")
        content += row("L-2", rating="maybe")
        summary = self.summarize(content)
        self.assertEqual(summary["rated"], 1)
        self.assertEqual(summary["csat_pct"], 100.0)

    def test_avg_duration_excludes_invalid(self):
        content = HEADER
        content += row("L-1", duration="300")
        content += row("L-2", duration="three")
        summary = self.summarize(content)
        self.assertEqual(summary["avg_duration"], 300.0)

    def test_followup_days_variant(self):
        summary = self.summarize(
            open(os.path.join(EXAMPLES, "sample.csv")).read(),
            followup_days=7)
        self.assertEqual(summary["bad_no_followup"], 0)
        self.assertEqual(summary["findings"], 24)
        self.assertEqual(summary["errors"], 11)

    def test_min_duration_variant(self):
        summary = self.summarize(
            open(os.path.join(EXAMPLES, "sample.csv")).read(),
            min_duration=1200)
        self.assertEqual(summary["unrated_long"], 1)
        self.assertEqual(summary["findings"], 29)

    def test_cluster_min_variant(self):
        summary = self.summarize(
            open(os.path.join(EXAMPLES, "sample.csv")).read(),
            cluster_min=5)
        self.assertEqual(summary["agent_clusters"], 1)
        self.assertEqual(summary["findings"], 29)

    def test_slow_response_variant(self):
        summary = self.summarize(
            open(os.path.join(EXAMPLES, "sample.csv")).read(),
            slow_response=60)
        self.assertEqual(summary["slow_bad"], 6)
        self.assertEqual(summary["findings"], 34)


class TestOutput(unittest.TestCase):
    """Text, JSON, --check, --strict, and --out behaviour."""

    def run_cli(self, content, args):
        path = write_csv(content)
        stdout = io.StringIO()
        with redirect_stdout(stdout):
            code = lrd.main([path] + args)
        return code, stdout.getvalue()

    def test_text_output_has_tables(self):
        code, output = self.run_cli(
            HEADER + row(), ["--as-of", "2026-12-02"])
        self.assertEqual(code, 0)
        self.assertIn("Per-agent summary:", output)
        self.assertIn("Per-group summary:", output)
        self.assertIn("Ratings are clean.", output)

    def test_sample_per_day_rows(self):
        path = os.path.join(EXAMPLES, "sample.csv")
        stdout = io.StringIO()
        with redirect_stdout(stdout):
            code = lrd.main([path, "--as-of", "2026-12-02"])
        self.assertEqual(code, 0)
        before, _, table = stdout.getvalue().partition("Per-day summary:\n")
        self.assertIn("Per-group summary:", before)
        self.assertEqual(table.splitlines(), [
            "date       chats rated good  csat%",
            "2026-11-25     1     1    0    0.0",
            "2026-11-26     2     2    1   50.0",
            "2026-11-27     2     2    0    0.0",
            "2026-11-28     3     3    1   33.3",
            "2026-11-29     1     1    0    0.0",
            "2026-11-30    12     8    7   87.5",
            "2026-12-01     8     7    2   28.6",
            "2026-12-05     1     1    1  100.0",
        ])

    def test_unrated_day_uses_start_date_as_written(self):
        content = HEADER
        content += row("L-1", started="2026-11-30T23:30:00-05:00",
                       rating="unrated")
        content += row("L-2", started="30/11/2026", rating="")
        code, output = self.run_cli(content, ["--as-of", "2026-12-02"])
        self.assertEqual(code, 0)
        self.assertEqual(output.splitlines()[-3:], [
            "2026-11-30     2     0    0      -", "", "Ratings are clean."])

    def test_json_output(self):
        code, output = self.run_cli(
            HEADER + row(), ["--as-of", "2026-12-02", "--json"])
        self.assertEqual(code, 0)
        report = json.loads(output)
        self.assertEqual(report["chats"], 1)
        self.assertEqual(report["findings"], [])
        self.assertEqual(report["per_agent"][0]["agent"], "Ana")
        self.assertNotIn("per_day", report)

    def test_check_fails_on_error(self):
        code, output = self.run_cli(
            HEADER + row(started="2026-11-28 09:00", rating="bad"),
            ["--as-of", "2026-12-02", "--check"])
        self.assertEqual(code, 1)

    def test_check_passes_on_warnings_only(self):
        path = os.path.join(EXAMPLES, "warnings-only.csv")
        stdout = io.StringIO()
        with redirect_stdout(stdout):
            code = lrd.main([path, "--check"])
        self.assertEqual(code, 0)

    def test_strict_fails_on_warnings(self):
        path = os.path.join(EXAMPLES, "warnings-only.csv")
        stdout = io.StringIO()
        with redirect_stdout(stdout):
            code = lrd.main([path, "--check", "--strict"])
        self.assertEqual(code, 1)

    def test_check_fails_on_sample(self):
        path = os.path.join(EXAMPLES, "sample.csv")
        stdout = io.StringIO()
        with redirect_stdout(stdout):
            code = lrd.main([path, "--as-of", "2026-12-02",
                             "--check"])
        self.assertEqual(code, 1)

    def test_clean_check_passes(self):
        path = os.path.join(EXAMPLES, "clean.csv")
        stdout = io.StringIO()
        with redirect_stdout(stdout):
            code = lrd.main([path, "--check"])
        self.assertEqual(code, 0)

    def test_out_writes_file(self):
        path = write_csv(HEADER + row())
        out_path = path + ".out"
        stdout = io.StringIO()
        with redirect_stdout(stdout):
            code = lrd.main([path, "--as-of", "2026-12-02",
                             "--out", out_path])
        self.assertEqual(code, 0)
        self.assertEqual(stdout.getvalue(), "")
        with open(out_path, encoding="utf-8") as handle:
            self.assertIn("Ratings are clean.", handle.read())

    def test_bad_as_of(self):
        code, output = self.run_cli(HEADER + row(),
                                    ["--as-of", "not-a-date"])
        self.assertEqual(code, 2)

    def test_negative_followup_days(self):
        code, output = self.run_cli(HEADER + row(),
                                    ["--followup-days", "-1"])
        self.assertEqual(code, 2)

    def test_negative_min_duration(self):
        code, output = self.run_cli(HEADER + row(),
                                    ["--min-duration", "-1"])
        self.assertEqual(code, 2)

    def test_negative_slow_response(self):
        code, output = self.run_cli(HEADER + row(),
                                    ["--slow-response", "-1"])
        self.assertEqual(code, 2)

    def test_cluster_min_below_one(self):
        code, output = self.run_cli(HEADER + row(),
                                    ["--cluster-min", "0"])
        self.assertEqual(code, 2)

    def test_missing_file(self):
        stdout = io.StringIO()
        with redirect_stdout(stdout):
            code = lrd.main(["/nonexistent/ratings.csv"])
        self.assertEqual(code, 2)

    def test_finding_str(self):
        finding = lrd.Finding("L-1", "bad-rating-no-followup",
                              "error", "no note")
        self.assertEqual(
            str(finding),
            "ERROR [bad-rating-no-followup] L-1: no note")
        self.assertEqual(finding.as_dict(), {
            "chat": "L-1", "rule": "bad-rating-no-followup",
            "severity": "error", "message": "no note"})


if __name__ == "__main__":
    unittest.main()
