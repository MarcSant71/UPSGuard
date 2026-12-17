from __future__ import annotations

import datetime as dt

import pytest

from upsguard.config import Config
from upsguard.engine import Engine, Kind, format_duration

from .helpers import T0, at, status


@pytest.fixture
def cfg() -> Config:
    c = Config()
    c.telegram.heartbeat_time = ""  # tested on its own
    return c


def started(cfg: Config) -> Engine:
    engine = Engine(cfg)
    events = engine.start(T0, status(0))
    assert [e.kind for e in events] == [Kind.STARTED]
    return engine


def run(engine: Engine, readings: list[tuple[float, object]]) -> list:
    """Feed (seconds, status-or-None) readings; return all events."""
    events = []
    for seconds, reading in readings:
        events += engine.update(at(seconds), reading)
    return events


def kinds(events: list) -> list[Kind]:
    return [e.kind for e in events]


def test_steady_online_is_quiet(cfg: Config) -> None:
    engine = started(cfg)
    assert run(engine, [(t, status(t)) for t in range(5, 600, 5)]) == []
    assert engine.state == "ONLINE"


def test_short_blip_is_ignored(cfg: Config) -> None:
    engine = started(cfg)
    events = run(engine, [(5, status(5, on_battery=True)), (10, status(10)), (15, status(15))])
    assert events == []


def test_power_fail_and_restore(cfg: Config) -> None:
    engine = started(cfg)
    events = run(engine, [(5, status(5, on_battery=True)), (10, status(10, on_battery=True))])
    assert kinds(events) == [Kind.POWER_FAIL]
    assert events[0].urgent and "on battery" in events[0].message
    assert engine.state == "ON_BATTERY"

    events = run(engine, [(40, status(40)), (45, status(45))])
    assert kinds(events) == [Kind.POWER_RESTORED]
    assert "after 40s on battery" in events[0].message
    assert engine.state == "ONLINE"


def test_shutdown_after_two_minutes_on_battery(cfg: Config) -> None:
    engine = started(cfg)
    events = run(engine, [(t, status(t, on_battery=True, capacity=90)) for t in range(5, 130, 5)])
    assert kinds(events) == [Kind.POWER_FAIL, Kind.SHUTDOWN]
    shutdown = events[1]
    assert shutdown.timestamp == at(125)  # first seen on battery at 5 s
    assert shutdown.reason == "2m00s on battery"
    assert engine.state == "SHUTDOWN"
    # requested only once
    assert run(engine, [(t, status(t, on_battery=True)) for t in range(130, 200, 5)]) == []


def test_shutdown_at_minimum_capacity(cfg: Config) -> None:
    engine = started(cfg)
    # 11.60 V/battery is ~21 %, 11.55 V ~19 % (the UPS's own capacity figure is ignored)
    events = run(
        engine,
        [(5, status(5, on_battery=True, battery_v=69.6, capacity=90)),
         (10, status(10, on_battery=True, battery_v=69.3, capacity=90))],
    )  # fmt: skip
    assert kinds(events) == [Kind.POWER_FAIL, Kind.SHUTDOWN]
    assert events[1].reason == "battery at ~19%"


def test_ups_capacity_figure_does_not_shut_down(cfg: Config) -> None:
    """Today's outage: the UPS said 71 % after 45 s while the battery was full."""
    engine = started(cfg)
    events = run(engine, [(t, status(t, on_battery=True, capacity=10)) for t in range(5, 30, 5)])
    assert kinds(events) == [Kind.POWER_FAIL]
    assert "battery ~100% (12.72 V/battery)" in events[0].message


def test_messages_follow_the_charge_through_an_outage(cfg: Config) -> None:
    engine = started(cfg)
    run(engine, [(5, status(5, on_battery=True)), (10, status(10, on_battery=True))])
    run(engine, [(15, status(15, on_battery=True, battery_v=73.2))])  # ~12.2 V/battery, ~60 %
    events = run(engine, [(20, status(20, battery_v=83.1)), (25, status(25, battery_v=83.1))])
    assert kinds(events) == [Kind.POWER_RESTORED]
    assert "battery charging (~60% at the end of the outage)" in events[0].message
    assert engine.battery_estimate()["percent"] == 60
    run(engine, [(30, status(30))])  # back to float voltage
    assert engine.battery_estimate()["percent"] == 100


def test_low_battery_flag_shuts_down_at_once(cfg: Config) -> None:
    engine = started(cfg)
    events = run(engine, [(5, status(5, on_battery=True, battery_low=True))])
    assert kinds(events) == [Kind.SHUTDOWN]  # before the power-fail confirmation
    assert events[0].reason == "the UPS reports battery low"


def test_low_battery_flag_on_line_does_not_shut_down(cfg: Config) -> None:
    engine = started(cfg)
    events = run(engine, [(t, status(t, battery_low=True, capacity=15)) for t in range(5, 60, 5)])
    assert Kind.SHUTDOWN not in kinds(events)


def test_shutdown_disabled_flag_option(cfg: Config) -> None:
    cfg.shutdown.on_low_battery_flag = False
    engine = started(cfg)
    assert run(engine, [(5, status(5, on_battery=True, battery_low=True))]) == []


def test_restore_after_shutdown_rearms(cfg: Config) -> None:
    engine = started(cfg)
    run(engine, [(t, status(t, on_battery=True)) for t in range(5, 130, 5)])
    assert engine.shutdown_requested
    events = run(engine, [(130, status(130)), (135, status(135))])
    assert kinds(events) == [Kind.POWER_RESTORED, Kind.SHUTDOWN_CANCELLED]
    assert not engine.shutdown_requested and engine.state == "ONLINE"


def test_restore_without_shutdown_cancels_nothing(cfg: Config) -> None:
    engine = started(cfg)
    run(engine, [(5, status(5, on_battery=True)), (10, status(10, on_battery=True))])
    events = run(engine, [(15, status(15)), (20, status(20))])
    assert kinds(events) == [Kind.POWER_RESTORED]


def test_comm_lost_and_restored(cfg: Config) -> None:
    engine = started(cfg)
    events = run(engine, [(t, None) for t in range(5, 60, 5)])
    assert kinds(events) == [Kind.COMM_LOST]
    assert events[0].timestamp == at(30)
    assert engine.state == "COMM_LOST"
    events = run(engine, [(60, status(60))])
    assert kinds(events) == [Kind.COMM_RESTORED]


def test_comm_lost_on_battery_keeps_shutdown_timer(cfg: Config) -> None:
    engine = started(cfg)
    readings = [(5, status(5, on_battery=True)), (10, status(10, on_battery=True))]
    readings += [(t, None) for t in range(15, 130, 5)]
    events = run(engine, readings)
    assert kinds(events) == [Kind.POWER_FAIL, Kind.COMM_LOST, Kind.SHUTDOWN]
    assert "shutdown timer keeps running" in events[1].message
    assert events[2].timestamp == at(125)


def test_overload_alarm_raised_and_cleared(cfg: Config) -> None:
    engine = started(cfg)
    events = run(engine, [(5, status(5, load=95)), (10, status(10, load=96))])
    assert kinds(events) == [Kind.ALARM]
    assert "Overload (load 96%)" in events[0].message  # value when confirmed
    events = run(engine, [(15, status(15)), (20, status(20))])
    assert kinds(events) == [Kind.ALARM_CLEARED]
    assert "Overload" in events[0].message


def test_ups_warning_bits_become_alarms(cfg: Config) -> None:
    engine = started(cfg)
    events = run(engine, [(5, status(5, warnings=(9,))), (10, status(10, warnings=(9,)))])
    assert kinds(events) == [Kind.ALARM]
    assert "Fan alarm" in events[0].message
    events = run(engine, [(15, status(15)), (20, status(20))])
    assert kinds(events) == [Kind.ALARM_CLEARED]


def test_fault_and_overtemp(cfg: Config) -> None:
    engine = started(cfg)
    events = run(engine, [(5, status(5, fault=True, temp=56)), (10, status(10, fault=True, temp=56))])
    assert sorted(e.message for e in events) == [
        "Alarm - High temperature (56.0 °C)",
        "Alarm - UPS fault: reported by the UPS",
    ]


def test_daily_heartbeat() -> None:
    cfg = Config()
    cfg.telegram.heartbeat_time = "12:01"
    engine = Engine(cfg)
    engine.start(T0, status(0))
    assert run(engine, [(55, status(55))]) == []
    events = run(engine, [(60, status(60))])
    assert kinds(events) == [Kind.HEARTBEAT]
    assert "Monitor active - power OK" in events[0].message and "battery 100%" in events[0].message
    assert run(engine, [(65, status(65))]) == []
    next_day = at(60) + dt.timedelta(days=1)
    assert kinds(engine.update(next_day, None)) == [Kind.COMM_LOST, Kind.HEARTBEAT]


def test_format_duration() -> None:
    assert format_duration(5) == "5s"
    assert format_duration(95) == "1m35s"
    assert format_duration(3 * 3600 + 120) == "3h02m"


def test_messages_in_portuguese() -> None:
    from upsguard.i18n import set_language

    set_language("pt")
    try:
        engine = Engine(Config())
        started = engine.start(T0, status(0))
        assert started[0].message.startswith("Monitoramento iniciado (bateria 100% (carregada)")
        events = run(engine, [(1, status(1, on_battery=True)), (6, status(6, on_battery=True))])
        assert events[0].message.startswith("Falta de energia - usando a bateria (bateria ~")
        assert "V/bateria" in events[0].message and "carga " in events[0].message
        events = run(engine, [(130, status(130, on_battery=True))])
        assert events[0].kind is Kind.SHUTDOWN and events[0].message.startswith("Desligando o PC - 2m09s em bateria")
        (stopped,) = engine.stop(at(200), "o Windows está desligando")
        assert stopped.message == "Monitoramento parado: o Windows está desligando"
    finally:
        set_language("en")
