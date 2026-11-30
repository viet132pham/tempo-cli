"""Offline tests for tempo-cli (no network, no token). Run: python3 -I -m unittest discover -s tests -v"""
import argparse
import contextlib
import importlib.machinery
import importlib.util
import io
import json
import os
import unittest
from datetime import date

SCRIPT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tempo")
_loader = importlib.machinery.SourceFileLoader("tempo_cli", SCRIPT)
_spec = importlib.util.spec_from_loader("tempo_cli", _loader)
t = importlib.util.module_from_spec(_spec)
_loader.exec_module(t)

DAY = date(2026, 11, 16)
LOG_TYPE = {"key": "_testlogtype_", "name": "Log type", "type": "STATIC_LIST", "required": True,
            "names": {"id-task": "Làm task", "id-review": "Review code"}}
OT_TYPE = {"key": "_testOT_", "name": "OT Type", "type": "STATIC_LIST", "required": False,
           "names": {"id-cs": "OT-CS", "id-sd": "OT-SD"}}
ATTRS = {"_testlogtype_": LOG_TYPE, "_testOT_": OT_TYPE}
PLAN = {"id": 1, "startTime": "09:00", "planItem": {"type": "ISSUE", "id": "78879"},
        "plannedTime": {"days": {"values": [{"date": "2026-11-16", "plannedSeconds": 9900}]}}}
WORKLOGS = [
    {"tempoWorklogId": 11, "issue": {"id": 78737}, "startDate": "2026-11-16", "startTime": "08:00:00",
     "timeSpentSeconds": 3600, "description": "Working on work item DEMO-823",
     "attributes": {"values": [{"key": "_testlogtype_", "value": "id-task"}]}},
    {"tempoWorklogId": 12, "issue": {"id": 79208}, "startDate": "2026-11-16", "startTime": "09:00:00",
     "timeSpentSeconds": 1800, "description": "Working on work item DMAGENTOBE-11",
     "attributes": {"values": []}},
]
CONF = {"account_id": "5f1a2b3c4d5e6f7a8b9c0d1e"}


class FakeClient:
    """Stand-in Client: records requests, returns fake data."""

    base = "https://api.tempo.io/4"

    def __init__(self):
        self.posted = []

    def request(self, method, path, params=None, body=None):
        if path == "/work-attributes":
            return {"results": list(ATTRS.values())}
        if path.startswith("/user-schedule/"):
            return {"results": [{"date": "2026-11-16", "requiredSeconds": 27900}]}
        if method == "POST" and path == "/worklogs":
            self.posted.append(body)
            return {"tempoWorklogId": 999}
        raise AssertionError("unexpected request: %s %s" % (method, path))

    def paged(self, path, params):
        if path.startswith("/worklogs/user/"):
            return iter([dict(w) for w in WORKLOGS])
        if path.startswith("/plans/user/"):
            return iter([dict(PLAN)])
        raise AssertionError("unexpected paged call: %s" % path)


def run(cmd, cli=None, **kw):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        cmd(cli or FakeClient(), CONF, argparse.Namespace(**kw))
    return out.getvalue()


class ParseTest(unittest.TestCase):
    def test_duration(self):
        for value, seconds in [("2h", 7200), ("30m", 1800), ("1h30m", 5400), ("1.5h", 5400), ("1h 15m", 4500)]:
            self.assertEqual(t.parse_duration(value), seconds)
        for bad in ["90", "0m", "25h", "abc", ""]:
            with self.assertRaises(t.UsageError):
                t.parse_duration(bad)

    def test_fmt_dur(self):
        self.assertEqual([t.fmt_dur(s) for s in (0, 1800, 3600, 9900)], ["0m", "30m", "1h", "2h45m"])

    def test_day_and_range(self):
        self.assertEqual(t.parse_day("2026-11-16"), DAY)
        with self.assertRaises(t.UsageError):
            t.parse_day("16/11/2026")
        week = argparse.Namespace(week=True, date="2026-11-19", from_=None, to=None)
        self.assertEqual(t.resolve_range(week), (date(2026, 11, 16), date(2026, 11, 22)))
        backwards = argparse.Namespace(week=False, date=None, from_="2026-11-20", to="2026-11-10")
        with self.assertRaises(t.UsageError):
            t.resolve_range(backwards)

    def test_issue_id(self):
        self.assertEqual(t.parse_issue_id(" 74929 "), 74929)
        with self.assertRaises(t.UsageError):
            t.parse_issue_id("DMAGENTOBE-8")

    def test_account_id_from_url(self):
        for value in ["5f1a2b3c4d5e6f7a8b9c0d1e?cloudId=x",
                      "https://x.atlassian.net/jira/people/5f1a2b3c4d5e6f7a8b9c0d1e?cloudId=x"]:
            self.assertEqual(t.clean_account_id(value), "5f1a2b3c4d5e6f7a8b9c0d1e")

    def test_norm(self):
        self.assertEqual(t.norm("Làm task"), t.norm("lam TASK"))
        self.assertEqual(t.norm("Đi họp"), "di hop")


class PlanTest(unittest.TestCase):
    def test_plan_days_from_api_and_fallback(self):
        self.assertEqual(list(t.plan_days(PLAN, DAY, DAY)), [("2026-11-16", 9900)])
        recurring = {"startDate": "2026-11-13", "endDate": "2026-11-18", "plannedSecondsPerDay": 3600}
        self.assertEqual([d for d, _ in t.plan_days(recurring, DAY, date(2026, 11, 22))],
                         ["2026-11-16", "2026-11-17", "2026-11-18"])


class AttributeTest(unittest.TestCase):
    def test_value_by_name(self):
        self.assertEqual(t.attribute_value(LOG_TYPE, "review code"), "id-review")
        self.assertEqual(t.attribute_value(LOG_TYPE, "Làm task"), "id-task")
        with self.assertRaises(t.UsageError):
            t.attribute_value(LOG_TYPE, "abc")

    def test_find(self):
        self.assertIs(t.find_attribute(ATTRS, "log type"), LOG_TYPE)
        self.assertIsNone(t.find_attribute(ATTRS, "Account"))


class DayTest(unittest.TestCase):
    def test_json(self):
        data = json.loads(run(t.cmd_day, day="2026-11-16", json=True, raw=False))
        self.assertEqual((data["requiredSeconds"], data["bookedSeconds"], data["loggedSeconds"]), (27900, 9900, 5400))
        self.assertEqual(data["remainingSeconds"], 22500)
        self.assertEqual((data["bookings"][0]["issueId"], data["bookings"][0]["startTime"]), ("78879", "09:00"))
        self.assertEqual([w["issueId"] for w in data["worklogs"]], ["78737", "79208"])
        self.assertEqual(data["worklogs"][0]["attributes"], {"Log type": "Làm task"})

    def test_text(self):
        text = run(t.cmd_day, day="2026-11-16", json=False, raw=False)
        self.assertIn("booked 2h45m · logged 1h30m · left 6h15m", text)
        self.assertIn("09:00  issue 78879", text)


class LogTest(unittest.TestCase):
    def log(self, issue_id, duration, cli=None, **kw):
        opts = dict(issue_id=issue_id, duration=duration, desc="Fix header", type="Làm task", ot=None,
                    date="2026-11-16", start=None, dry_run=False, json=True)
        opts.update(kw)
        return json.loads(run(t.cmd_log, cli=cli, **opts))

    def test_post_body(self):
        cli = FakeClient()
        out = self.log("78737", "30m", cli=cli)
        body = cli.posted[0]
        self.assertEqual(out["createdId"], 999)
        self.assertEqual((body["issueId"], body["description"]), (78737, "Fix header"))
        self.assertEqual(body["startTime"], "09:30:00")  # after the last worklog (09:00 + 30m)
        self.assertEqual(body["attributes"], [{"key": "_testlogtype_", "value": "id-task"}])
        self.assertEqual(out["worklog"]["startTimeSource"], "after_last_worklog")
        self.assertEqual((out["loggedBeforeSeconds"], out["loggedAfterSeconds"]), (5400, 7200))

    def test_dry_run_sends_nothing(self):
        cli = FakeClient()
        out = self.log("78737", "1h", cli=cli, dry_run=True, type="review code", ot="ot-cs", start="14:00")
        self.assertEqual(cli.posted, [])
        self.assertTrue(out["dryRun"])
        self.assertIsNone(out["createdId"])
        self.assertEqual(out["worklog"]["attributes"], {"Log type": "Review code", "OT Type": "OT-CS"})
        self.assertEqual(out["worklog"]["startTime"], "14:00")

    def test_rejected_before_post(self):
        for kw in ({"issue_id": "DMAGENTOBE-8"}, {"type": "abc"}, {"desc": "  "}, {"duration": "abc"}):
            cli = FakeClient()
            opts = dict({"issue_id": "78737", "duration": "30m"}, **kw)
            with self.assertRaises(t.UsageError):
                self.log(opts.pop("issue_id"), opts.pop("duration"), cli=cli, **opts)
            self.assertEqual(cli.posted, [])


class ClientGuardTest(unittest.TestCase):
    def test_refuses_foreign_url(self):
        with self.assertRaises(t.TempoError):
            t.Client("https://api.tempo.io/4", "x").request("GET", "https://evil.example/4/x")

    def test_exit_codes(self):
        self.assertEqual((t.TempoError.exit_code, t.UsageError.exit_code, t.AuthError.exit_code), (1, 2, 3))


if __name__ == "__main__":
    unittest.main()
