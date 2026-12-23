import sys
import unittest
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from helpdesk_triage import classify, priority_for, triage, triage_all

NOW = datetime.fromisoformat("2026-12-23T11:00:00")


def row(**kw):
    base = {"id": "1", "title": "test", "description": "", "affected_users": "1",
            "service_down": "no", "created_at": "2026-12-23T10:00:00"}
    base.update(kw)
    return base


class ClassifyTests(unittest.TestCase):
    def test_network_arabic(self):
        self.assertEqual(classify("الشبكة لا تعمل"), "network")

    def test_security_english(self):
        self.assertEqual(classify("phishing email received"), "security")

    def test_printer(self):
        self.assertEqual(classify("الطابعة لا تطبع"), "printer")

    def test_general_fallback(self):
        self.assertEqual(classify("سؤال عام"), "general")


class PriorityTests(unittest.TestCase):
    def test_thresholds(self):
        self.assertEqual(priority_for(70), "P1")
        self.assertEqual(priority_for(40), "P2")
        self.assertEqual(priority_for(15), "P3")
        self.assertEqual(priority_for(0), "P4")

    def test_outage_many_users_is_p1(self):
        t = triage(row(title="network outage", affected_users="30", service_down="yes"), NOW)
        self.assertEqual(t.priority, "P1")
        self.assertEqual(t.category, "network")

    def test_single_password_reset_is_low(self):
        t = triage(row(title="password reset", description="forgot password"), NOW)
        self.assertIn(t.priority, ("P3", "P4"))
        self.assertEqual(t.category, "account")

    def test_breached_sla(self):
        t = triage(row(title="network outage", affected_users="30", service_down="yes",
                       created_at="2026-12-22T10:00:00"), NOW)
        self.assertEqual(t.status, "breached")
        self.assertLess(t.hours_remaining, 0)

    def test_queue_sorted_by_priority(self):
        rows = [row(id="low", title="password reset"),
                row(id="high", title="network outage", affected_users="30", service_down="yes")]
        queue = triage_all(rows, NOW)
        self.assertEqual(queue[0].ticket_id, "high")


if __name__ == "__main__":
    unittest.main()
