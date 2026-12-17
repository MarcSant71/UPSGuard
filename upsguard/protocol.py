"""Expected reply formats of the read-only queries, used to pair each reply with its query.

The USB link is shared (input reports reach every open handle, e.g. ViewPower's too) and the
firmware can answer late, so a line read after sending a query is not necessarily its reply.
"""

from __future__ import annotations

import re

_N = r"[\d.-]+"  # numeric field; '---.-' means "not available"

REPLY_PATTERNS: dict[str, re.Pattern[str]] = {
    "QPI": re.compile(r"^\(PI\d\d$"),
    "QID": re.compile(r"^\([0-9A-Z]{8,24}$"),  # uppercase only: QFLAG's reply is mixed case
    "QVFW": re.compile(r"^\(VERFW:\S+$"),
    "QMD": re.compile(r"^\(#*[\w-]+ #*\d+ \d+ \d/\d \d+ \d+ \d+ " + _N + r"$"),
    "QRI": re.compile(rf"^\({_N} {_N} {_N} {_N}$"),
    "QGS": re.compile(rf"^\((?:{_N} ){{11}}[01]{{12}}$"),
    "QBV": re.compile(rf"^\({_N} \d\d \d\d \d{{3}} \d{{3}}$"),
    "QWS": re.compile(r"^\([01]{64}$"),
    "QFS": re.compile(r"^\((?:OK|\d\d(?: \S+)+)$"),
    "QFLAG": re.compile(r"^\(E[a-z]*D[a-z]*$"),
    "Q1": re.compile(rf"^\((?:{_N} ){{7}}[01]{{8}}$"),
    "F": re.compile(rf"^#{_N} {_N} {_N} {_N}$"),
    "I": re.compile(r"^#.{15,}$"),
}

# Seen on the link but not sent by us (other programs' polls): only used to label them.
OTHER_PATTERNS: dict[str, re.Pattern[str]] = {
    "QMOD": re.compile(r"^\([PSYLBTFEDCH]$"),
}

NAK = "(NAK"


def classify(line: str) -> list[str]:
    """Every command whose reply format matches ``line`` (QRI and QGS-like replies can overlap)."""
    names = [cmd for cmd, pat in REPLY_PATTERNS.items() if pat.match(line)]
    names += [cmd for cmd, pat in OTHER_PATTERNS.items() if pat.match(line)]
    return names


def matches(command: str, line: str) -> bool:
    pattern = REPLY_PATTERNS.get(command)
    return bool(pattern and pattern.match(line))
