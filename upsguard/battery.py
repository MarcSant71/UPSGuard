"""Battery charge and runtime, as ViewPower shows them.

ViewPower (protocol PI01) takes both straight from the UPS's QBV reply, with no calculation of
its own, and its "shut down at X %" compares that same charge figure. UPSGuard does the same:

* charge: the UPS's figure (``status.ups_capacity``); it rises while the UPS recharges (the
  manual: ~4 h to get back to 90 %, 5 h to full);
* runtime: the UPS's figure (``status.ups_runtime_minutes``).

Only when the UPS gives no figure: the charge from the battery voltage on battery (100 % at
the charger's float voltage on line), and the runtime from the bank's energy over the load.

The load the UPS reports reads 0-1 % for a moment when it switches to battery (a 5-8 % load
read 0 % on the probed unit), so the load shown is never below the median of the last ~5
minutes of readings.
"""

from __future__ import annotations

import statistics
from collections import deque

from .config import BatterySettings
from .i18n import number, tr
from .status import UpsStatus

NOMINAL_VOLTS = 12.0
USABLE_FRACTION = 0.85  # lead-acid: don't count on the last ~15 %
INVERTER_EFFICIENCY = 0.90
IDLE_WATTS = 15.0  # the UPS's own consumption on battery
LOAD_WINDOW = 60  # readings (5 min at the default 5 s poll)


def runtime_minutes(
    percent: int | None, status: UpsStatus, settings: BatterySettings, load: float | None = None
) -> int | None:
    """The UPS's own runtime figure (as ViewPower shows it); computed only when it gives none.
    ``load``: the smoothed load (BatteryTracker.load); defaults to the UPS's reading."""
    if status.ups_runtime_minutes is not None:
        return status.ups_runtime_minutes
    if load is None:
        load = status.general.load_percent
    if percent is None or load is None:
        return None
    energy_wh = status.battery_count * NOMINAL_VOLTS * settings.capacity_ah * USABLE_FRACTION * percent / 100
    draw_w = load / 100 * settings.rated_watts / INVERTER_EFFICIENCY + IDLE_WATTS
    return int(energy_wh / draw_w * 60)


class BatteryTracker:
    """The battery charge (shown, and used for the shutdown at X %) and the smoothed load.

    The charge is the UPS's own figure, as ViewPower uses it. Without one: the voltage estimate
    on battery; on line (where the charger's voltage hides the charge) 100 % at the float
    voltage, else what was left at the end of the outage.
    """

    def __init__(self) -> None:
        self._after_outage: int | None = None
        self._loads: deque[int] = deque(maxlen=LOAD_WINDOW)

    def seed(self, loads: list[int]) -> None:
        """Loads from before a restart (Recorder.recent_loads), oldest first."""
        self._loads.extend(loads)

    def observe(self, status: UpsStatus | None) -> None:
        """Call once per reading, before percent()/describe()."""
        if status is None:
            return
        if status.general.load_percent is not None:
            self._loads.append(status.general.load_percent)
        if status.on_battery:
            self._after_outage = status.battery_percent
        elif status.battery_state == "charged":
            self._after_outage = None

    def percent(self, status: UpsStatus | None) -> int | None:
        if status is None:
            return None
        if status.ups_capacity is not None:
            return status.ups_capacity
        if status.on_battery:
            return status.battery_percent
        if status.battery_state == "charged":
            return 100
        return self._after_outage

    @staticmethod
    def charging(status: UpsStatus) -> bool:
        return not status.on_battery and status.battery_state == "charging"

    def load(self, status: UpsStatus | None) -> float | None:
        """The load to show: this reading, but never below the median of the recent ones (the
        UPS reads ~0 % for a moment when it switches to battery)."""
        current = status.general.load_percent if status is not None else None
        if not self._loads:
            return current
        recent = statistics.median(self._loads)
        return recent if current is None else max(current, recent)

    def describe(self, status: UpsStatus, settings: BatterySettings) -> str:
        """E.g. 'battery 98% (12.70 V/battery), ~4h05m runtime' or 'battery 85% (charging)'."""
        percent = self.percent(status)
        vpb = status.volts_per_battery
        volts = number(vpb, 2) if vpb is not None else ""
        state = status.battery_state
        if percent is None:
            text = tr("bat_unknown", state=tr(f"bat_state_{state}"))
            if volts:
                text += f" ({tr('bat_volts', volts=volts)})"
        elif status.on_battery:
            text = tr("bat_discharging", percent=percent, volts=volts)
        elif self.charging(status):
            text = tr("bat_charging", percent=percent)
        else:
            text = tr("bat_online", percent=percent)
        minutes = runtime_minutes(percent, status, settings, self.load(status))
        if minutes is not None:
            h, m = divmod(minutes, 60)
            text += tr("bat_runtime", duration=f"{h}h{m:02d}m" if h else f"{m} min")
        return text
