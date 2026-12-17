"""Battery charge and runtime estimates.

The UPS's own capacity/runtime figures are unreliable: on the probed unit the capacity fell
from 99 to 71 % in 45 s at 4 % load (when only ~0.2 % of the charge was used) and the
runtime swung between 143 and 373 min within minutes. So UPSGuard estimates both itself:

* charge: from the battery voltage while on battery (``status.estimate_charge``); on line the
  charger voltage hides it, so "charged" (float voltage) counts as 100 %, and while it is still
  recharging after an outage the last estimate from that outage is kept;
* runtime: usable energy of the bank (count x 12 V x Ah) over what the inverter draws at the
  current load. With the defaults (6 x 12 V x 9 Ah, 2700 W) it gives ~4 h 45 min at 90 W,
  in line with the "up to 5 h at 90 W" TS Shara rates for the UPS Senno VT 3000.
"""

from __future__ import annotations

from .config import BatterySettings
from .i18n import number, tr
from .status import UpsStatus

NOMINAL_VOLTS = 12.0
USABLE_FRACTION = 0.85  # lead-acid: don't count on the last ~15 %
INVERTER_EFFICIENCY = 0.90
IDLE_WATTS = 15.0  # the UPS's own consumption on battery


def runtime_minutes(percent: int | None, status: UpsStatus, settings: BatterySettings) -> int | None:
    load = status.general.load_percent
    if percent is None or load is None:
        return None
    energy_wh = status.battery_count * NOMINAL_VOLTS * settings.capacity_ah * USABLE_FRACTION * percent / 100
    draw_w = load / 100 * settings.rated_watts / INVERTER_EFFICIENCY + IDLE_WATTS
    return int(energy_wh / draw_w * 60)


class BatteryTracker:
    """Keeps the charge estimate across the recharge after an outage."""

    def __init__(self) -> None:
        self._after_outage: int | None = None

    def percent(self, status: UpsStatus | None) -> int | None:
        if status is None:
            return None
        if status.on_battery:
            self._after_outage = status.battery_percent
            return self._after_outage
        if status.battery_state == "charged":
            self._after_outage = None
            return 100
        return self._after_outage  # charging: what was left at the end of the outage (or unknown)

    def describe(self, status: UpsStatus, settings: BatterySettings) -> str:
        """E.g. 'battery ~98% (12.70 V/battery), ~4h05m runtime' or 'battery charging'."""
        percent = self.percent(status)
        vpb = status.volts_per_battery
        volts = number(vpb, 2) if vpb is not None else ""
        state = status.battery_state
        if percent is None:
            text = tr("bat_unknown", state=tr(f"bat_state_{state}"))
            if volts:
                text += f" ({tr('bat_volts', volts=volts)})"
        elif state == "discharging":
            text = tr("bat_discharging", percent=percent, volts=volts)
        elif state == "charged":
            text = tr("bat_charged")
        else:
            text = tr("bat_charging", percent=percent)
        minutes = runtime_minutes(percent, status, settings)
        if minutes is not None:
            h, m = divmod(minutes, 60)
            text += tr("bat_runtime", duration=f"{h}h{m:02d}m" if h else f"{m} min")
        return text
