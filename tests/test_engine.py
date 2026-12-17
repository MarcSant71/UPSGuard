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
    # The UPS's own figure, as ViewPower's "shut down at X %" uses it.
    events = run(
        engine,
        [(5, status(5, on_battery=True, capacity=21)),
         (10, status(10, on_battery=True, capacity=19))],
    )  # fmt: skip
    assert kinds(events) == [Kind.POWER_FAIL, Kind.SHUTDOWN]
    assert events[1].reason == "battery at 19%"


def test_voltage_used_only_without_the_ups_figure(cfg: Config) -> None:
    engine = started(cfg)
    # 11.60 V/battery is ~21 %, 11.55 V ~19 %
    events = run(
        engine,
        [(5, status(5, on_battery=True, battery_v=69.6, capacity=None)),
         (10, status(10, on_battery=True, battery_v=69.3, capacity=None))],
    )  # fmt: skip
    assert kinds(events) == [Kind.POWER_FAIL, Kind.SHUTDOWN]
    assert events[1].reason == "battery at 19%"


def test_voltage_does_not_shut_down_when_the_ups_figure_is_high(cfg: Config) -> None:
    """As ViewPower: the UPS's figure decides, not the voltage."""
    engine = started(cfg)
    low_volts = [(t, status(t, on_battery=True, battery_v=69.3, capacity=80)) for t in range(5, 30, 5)]
    events = run(engine, low_volts)
    assert kinds(events) == [Kind.POWER_FAIL]
    assert "battery 80% (11.55 V/battery)" in events[0].message


def test_messages_follow_the_charge_through_an_outage(cfg: Config) -> None:
    engine = started(cfg)
    run(engine, [(5, status(5, on_battery=True)), (10, status(10, on_battery=True))])
    run(engine, [(15, status(15, on_battery=True, battery_v=73.2))])  # ~12.2 V/battery, ~60 %
    # On line: the UPS's own figure, as ViewPower shows it.
    events = run(engine, [(20, status(20, battery_v=83.1, capacity=62)), (25, status(25, battery_v=83.1, capacity=62))])
    assert kinds(events) == [Kind.POWER_RESTORED]
    assert "battery 62% (charging)" in events[0].message
    assert engine.battery_estimate()["percent"] == 62 and engine.battery_estimate()["charging"]
    run(engine, [(30, status(30, capacity=63))])  # float voltage, the UPS's figure still rising
    assert engine.battery_estimate()["percent"] == 63 and not engine.battery_estimate()["charging"]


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
        assert started[0].message.startswith("Monitoramento iniciado (bateria 100%, ~")
        events = run(engine, [(1, status(1, on_battery=True)), (6, status(6, on_battery=True))])
        assert events[0].message.startswith("Falta de energia - usando a bateria (bateria 100% (")
        assert "V/bateria" in events[0].message and "carga " in events[0].message
        events = run(engine, [(130, status(130, on_battery=True))])
        assert events[0].kind is Kind.SHUTDOWN and events[0].message.startswith("Desligando o PC - 2m09s em bateria")
        (stopped,) = engine.stop(at(200), "o Windows está desligando")
        assert stopped.message == "Monitoramento parado: o Windows está desligando"
    finally:
        set_language("en")


def test_popups_in_portuguese() -> None:
    """Short title and plain sentences; Telegram keeps the detailed message."""
    from upsguard.i18n import set_language

    set_language("pt")
    try:
        engine = Engine(Config())
        engine.start(T0, status(0, runtime=38))
        (fail,) = run(engine, [(1, status(1, on_battery=True, runtime=38)), (6, status(6, on_battery=True, runtime=38))])
        assert fail.popup.title == "UPSGuard - Alerta de Energia" and not fail.popup.info
        assert fail.popup.text == (
            "A energia da rede elétrica foi interrompida.\n"
            "O computador está operando pela bateria do nobreak.\n\n"
            "Autonomia restante estimada: 38 min."
        )
        (shutdown,) = run(engine, [(125, status(125, on_battery=True))])
        assert shutdown.popup.title == "UPSGuard - Desligando o Computador"
        assert shutdown.popup.text == (
            "A energia não voltou após 2 min.\nO computador será desligado em 60 s.\nSalve o seu trabalho."
        )
        restored, cancelled = run(engine, [(130, status(130)), (135, status(135))])
        assert restored.popup.title == "UPSGuard - Energia Restabelecida" and restored.popup.info
        assert restored.popup.text.startswith("A energia da rede elétrica voltou após 2 min")
        assert cancelled.popup.title == "UPSGuard - Desligamento Cancelado" and cancelled.popup.info
    finally:
        set_language("en")


def test_friendly_duration() -> None:
    from upsguard.engine import friendly_duration, runtime_text

    assert [friendly_duration(s) for s in (35, 120, 125, 3900)] == ["35 s", "2 min", "2 min 5 s", "1 h 05 min"]
    assert runtime_text(38) == "38 min" and runtime_text(129) == "2h09min"
