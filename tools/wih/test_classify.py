"""Regression tests for classify.py: one short made-up post per rule.

Run: python3 -m unittest discover -s tools/wih -p "test_*.py"
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import classify as C  # noqa: E402

CASES = [
    # Worldwide
    ("Acme | Backend Engineer | REMOTE (worldwide) | Full-time", "WORLDWIDE"),
    ("Acme | Austin, TX | REMOTE (Worldwide) or ONSITE | Full Time", "WORLDWIDE"),
    ("Acme - Senior Node.js Engineer - 100% Remote Worldwide", "WORLDWIDE"),
    ("Acme | World | Full-time | Remote", "WORLDWIDE"),
    ("Acme | NYC, Zug, World | ONSITE, REMOTE", "WORLDWIDE"),
    ("Acme | Engineer | REMOTE<p>It does not matter where you live, we pay the same.", "WORLDWIDE"),
    ("Acme | Engineer | Remote<p>We welcome candidates from all over the world.", "WORLDWIDE"),
    # EMEA
    ("Acme | Engineer | REMOTE (Europe) | Full-time", "EMEA"),
    ("Acme | Engineer | Remote (US/EU) | Full-time", "EMEA"),
    ("Acme | Engineers | REMOTE (Americas & Europe)", "EMEA"),
    ("Acme | Remote (EU/US only) | Full-time", "EMEA"),
    ("Acme | Big Data Engineer (Europe) | Remote", "EMEA"),
    # Time zone only
    ("Acme | Engineer | REMOTE, UTC-3 to UTC+3 | Full-time", "TZ"),
    ("Acme | Engineer | REMOTE (US Timezones)", "TZ"),
    ("Acme | Engineer | REMOTE (US timezones)<p>Overlap with our Boston team matters.", "TZ"),
    ("Acme | Engineer | Remote (within 5 hours of New York)", "TZ"),
    ("Acme | Engineer | Remote<p>You must overlap at least 4 hours with US Eastern time.", "TZ"),
    ("Acme | Engineer | REMOTE (2h CET overlap)", "TZ"),
    # One EMEA country
    ("Acme | Support Engineer | Remote (UK) | Full-time", "COUNTRY_EMEA"),
    # Remote, place not stated
    ("Acme | Engineer | REMOTE | Full-time", "UNSPECIFIED"),
    ("Acme | Engineer | NYC OR REMOTE | $100k", "UNSPECIFIED"),
    ("Acme | Engineer | San Francisco / Singapore / Remote", "UNSPECIFIED"),
    ("Acme | Engineer | REMOTE (US time zones preferred)", "UNSPECIFIED"),
    ("Acme | Engineer | REMOTE (US-Based Preferred)", "UNSPECIFIED"),
    # Not for EMEA
    ("Acme | Engineer | REMOTE (US) | Full-time", "NO"),
    ("Acme | Engineer | Remote (US or Canada)", "NO"),
    ("Acme | Engineer | REMOTE - USA (100%)", "NO"),
    ("Acme | Canada, US | Full-time | Hybrid/Remote", "NO"),
    ("Acme | Engineer | REMOTE | Full-time<p>US work authorization required.", "NO"),
    # A time-zone limit plus a US residency or permit requirement is US-only.
    ("Acme | Engineer | REMOTE (US timezones)<p>You must be authorized to work in the US.", "NO"),
    ("Acme | Engineer | REMOTE (US timezones)<p>Must be located in the United States.", "NO"),
    ("Acme | Engineer | REMOTE (US timezones)<p>US work permit required.", "NO"),
    ("Acme | Engineer | REMOTE (EST)<p>You need a work permit for the US.", "NO"),
    ("Acme | Engineer | REMOTE, anywhere BUT must have the legal right to work in the US", "NO"),
    ("Acme | Engineer | Port Orange, FL | Florida preferred, open to US remote", "NO"),
    ("Acme | Engineer | Berlin | ONSITE | no remote", "NO"),
    ("Acme | Engineer | London | ONSITE+PART REMOTE", "NO"),
    ("Acme | Engineer | Boston | Onsite<p>We relocate engineers from anywhere in the world.", "NO"),
    ("Acme | Engineer | Currently REMOTE / WFH, normally ON-SITE in SF", "NO"),
    ("Acme | Engineer | Berlin | Onsite<p>Our platform is used by 70 operators worldwide.", "NO"),
    ("Acme | Remote sensing engineer | Oslo | Onsite", "NO"),
]


class ClassifyTest(unittest.TestCase):
    def test_cases(self):
        for text, want in CASES:
            with self.subTest(text=text):
                got, why = C.classify(text)
                self.assertEqual(got, want, f"{text!r} -> {got} ({why})")


if __name__ == "__main__":
    unittest.main()
