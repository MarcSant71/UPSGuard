from __future__ import annotations

import pytest

from upsguard.protocol import classify, matches
from upsguard.status import (
    ParseError,
    parse_qbv,
    parse_qfs,
    parse_qgs,
    parse_qmod,
    parse_qws,
    read_status,
)
from upsguard.transport import Reply

# Replies captured from the TS Shara 3 kVA unit (stage 1)
QGS = "(112.4 60.0 109.4 60.0 000.3 005 187.9 187.9 081.7 ---.- 027.8 100000000001"
QBV = "(081.7 06 01 100 314"
QWS = "(" + "0" * 64
QMOD = "(L"
QFLAG = "(EpbroahczDsvegfm"
QID = "(0000000000000000000"


def test_parse_qgs_real_reply() -> None:
    g = parse_qgs(QGS)
    assert g.input_voltage == 112.4
    assert g.output_voltage == 109.4
    assert g.output_current == 0.3
    assert g.load_percent == 5
    assert g.battery_voltage == 81.7
    assert g.temperature == 27.8
    assert g.ups_type == "online"
    assert not (g.utility_fail or g.battery_low or g.bypass_active or g.ups_fault)
    assert not (g.test_in_progress or g.shutdown_active)


def test_parse_qgs_flags() -> None:
    g = parse_qgs(QGS[:-12] + "101101000000")
    assert g.utility_fail and g.battery_low and g.ups_fault
    assert not g.bypass_active


@pytest.mark.parametrize("bad", ["(112.4 60.0", "112.4 " * 11 + "100000000001", QGS[:-1] + "2"])
def test_parse_qgs_rejects_bad_replies(bad: str) -> None:
    with pytest.raises(ParseError):
        parse_qgs(bad)


def test_parse_qbv_qws_qmod() -> None:
    assert parse_qbv(QBV) == (100, 314)
    assert parse_qws(QWS) == ()
    assert parse_qws("(" + "0" * 7 + "1" + "1" + "0" * 55) == (7, 8)
    assert parse_qmod(QMOD) == "L"


def test_parse_qfs() -> None:
    assert parse_qfs("(OK") is None
    assert parse_qfs("(14 212.1 50.0 005.6 49.9 006 010.6 343.8 ---.- 026.2 021.8 01101100") == (
        "Inverter short-circuited (code 14)"
    )
    assert "Unknown fault" in (parse_qfs("(99 1 2") or "")


def test_reply_patterns_do_not_overlap() -> None:
    assert classify(QFLAG) == ["QFLAG"]  # QID used to match it too
    assert classify(QID) == ["QID"]
    assert classify(QWS) == ["QWS"]
    assert classify(QMOD) == ["QMOD"]
    assert matches("QGS", QGS) and not matches("QGS", QBV)


class FakeUps:
    def __init__(self, replies: dict[str, str | None]) -> None:
        self.replies = replies
        self.sent: list[str] = []

    def query(self, command: str, timeout_s: float = 3.0) -> Reply:
        self.sent.append(command)
        return Reply(command, self.replies.get(command), [], 1.0)


def test_read_status_skips_qfs_without_fault() -> None:
    ups = FakeUps({"QGS": QGS, "QBV": QBV, "QWS": QWS, "QMOD": QMOD, "QFS": "(14 1 2"})
    st = read_status(ups)
    assert "QFS" not in ups.sent  # QFS answers a made-up record when there is no fault
    assert st.battery_capacity == 100 and st.runtime_minutes == 314
    assert st.mode == "L" and not st.on_battery and st.fault is None
    assert st.errors == ()


def test_read_status_reads_qfs_on_fault() -> None:
    faulty = QGS[:-12] + "100001000001"
    ups = FakeUps({"QGS": faulty, "QBV": QBV, "QWS": QWS, "QMOD": "(F", "QFS": "(43 1 2"})
    st = read_status(ups)
    assert st.fault == "Overload fault (code 43)"


def test_read_status_tolerates_missing_optional_replies() -> None:
    st = read_status(FakeUps({"QGS": QGS}))
    assert st.battery_capacity is None and st.mode is None
    assert len(st.errors) == 3


def test_read_status_needs_qgs() -> None:
    from upsguard.status import CommError

    with pytest.raises(CommError):
        read_status(FakeUps({"QBV": QBV}))
