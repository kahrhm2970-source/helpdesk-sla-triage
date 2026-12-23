#!/usr/bin/env python3
"""Educational helpdesk ticket triage: classify, prioritise, compute SLA deadlines.

Reads tickets from CSV (sample data only), assigns a category and priority
(P1-P4) from transparent rules, and prints the work queue sorted by urgency.
No real ticketing system is contacted.
"""
import argparse
import csv
import json
import sys
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta

CATEGORY_KEYWORDS = {
    "security": ["ransomware", "phishing", "malware", "virus", "اختراق", "تصيد", "فيروس", "فدية"],
    "network": ["network", "internet", "wifi", "wi-fi", "lan", "vpn", "شبكة", "انترنت", "إنترنت", "واي فاي"],
    "account": ["password", "login", "account", "locked", "كلمة المرور", "تسجيل الدخول", "حساب", "مقفل"],
    "printer": ["printer", "printing", "طابعة", "طباعة"],
    "hardware": ["laptop", "screen", "keyboard", "mouse", "battery", "شاشة", "لوحة مفاتيح", "بطارية", "جهاز"],
    "software": ["outlook", "excel", "word", "application", "app", "برنامج", "تطبيق", "تحديث"],
}
CRITICAL_KEYWORDS = ["outage", "down", "ransomware", "cannot work", "توقف", "متعطل", "لا يعمل", "فدية"]
SLA_HOURS = {"P1": 4, "P2": 8, "P3": 24, "P4": 72}


@dataclass
class TriagedTicket:
    ticket_id: str
    title: str
    category: str
    priority: str
    score: int
    sla_deadline: str
    hours_remaining: float
    status: str  # breached | at_risk | on_track
    reasons: list


def classify(text: str) -> str:
    low = text.lower()
    best, best_hits = "general", 0
    for category, words in CATEGORY_KEYWORDS.items():
        hits = sum(1 for w in words if w in low)
        if hits > best_hits:
            best, best_hits = category, hits
    return best


def score_ticket(text: str, affected_users: int, service_down: bool):
    low = text.lower()
    score, reasons = 0, []
    if service_down:
        score += 50
        reasons.append("service_down")
    if affected_users >= 20:
        score += 30
        reasons.append("affected>=20")
    elif affected_users >= 5:
        score += 15
        reasons.append("affected>=5")
    elif affected_users >= 2:
        score += 5
        reasons.append("affected>=2")
    for word in CRITICAL_KEYWORDS:
        if word in low:
            score += 20
            reasons.append(f"keyword:{word}")
            break
    if classify(text) == "security":
        score += 25
        reasons.append("security_category")
    return score, reasons


def priority_for(score: int) -> str:
    if score >= 70:
        return "P1"
    if score >= 40:
        return "P2"
    if score >= 15:
        return "P3"
    return "P4"


def triage(row: dict, now: datetime) -> TriagedTicket:
    text = f"{row.get('title','')} {row.get('description','')}"
    affected = int(row.get("affected_users") or 1)
    service_down = str(row.get("service_down", "")).strip().lower() in ("1", "true", "yes", "نعم")
    created = datetime.fromisoformat(row["created_at"])
    score, reasons = score_ticket(text, affected, service_down)
    priority = priority_for(score)
    deadline = created + timedelta(hours=SLA_HOURS[priority])
    remaining = round((deadline - now).total_seconds() / 3600, 2)
    if remaining < 0:
        status = "breached"
    elif remaining <= SLA_HOURS[priority] * 0.25:
        status = "at_risk"
    else:
        status = "on_track"
    return TriagedTicket(
        ticket_id=row["id"], title=row.get("title", ""), category=classify(text),
        priority=priority, score=score, sla_deadline=deadline.isoformat(),
        hours_remaining=remaining, status=status, reasons=reasons,
    )


def triage_all(rows, now):
    return sorted((triage(r, now) for r in rows),
                  key=lambda t: (t.priority, t.hours_remaining))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv_file")
    parser.add_argument("--now", help="ISO timestamp, default: current time")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    now = datetime.fromisoformat(args.now) if args.now else datetime.now()
    with open(args.csv_file, newline="", encoding="utf-8") as fh:
        tickets = triage_all(list(csv.DictReader(fh)), now)
    if args.json:
        print(json.dumps([asdict(t) for t in tickets], ensure_ascii=False, indent=2))
    else:
        for t in tickets:
            print(f"{t.priority} [{t.status}] #{t.ticket_id} ({t.category}) "
                  f"score={t.score} deadline={t.sla_deadline} "
                  f"remaining={t.hours_remaining}h - {t.title}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
