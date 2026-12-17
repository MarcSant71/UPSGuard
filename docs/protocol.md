# Protocol notes (stage 1 findings)

Unit probed: TS Shara 3 kVA online UPS (double conversion, 110 V / 60 Hz, 72 V battery bank),
Voltronic OEM board, firmware `01060.09`, USB `0665:5161`.

## Transport

The USB side is a Cypress USB-serial bridge that Windows binds to its own HID driver
(class `HIDClass`, "USB Input Device"). It is **not** a HID Power Device, so Windows does not
show it as a battery. Its report descriptor:

```
06 00 ff  Usage Page (vendor 0xFF00)
09 01     Usage (1)
a1 01     Collection (Application)
  09 02 15 00 26 ff 00 75 08 95 08 81 82   Input:  8 bytes
  09 02 15 00 26 ff 00 75 08 95 08 91 82   Output: 8 bytes
c0
```

No report ID, so with hidapi:

- send: `write(b"\x00" + chunk)` for each 8-byte chunk of `COMMAND\r` (zero padded);
- receive: `read(8)` until `\r`; zero padding after the `\r` is discarded.

This is the framing of NUT's `nutdrv_qx` `cypress` subdriver, done through the native
Windows driver. **No Zadig/libusb is needed**, and no admin rights: a normal user can open it.

### Sharing the link

Several programs can open the device at once (ViewPower was running during the probe).
Windows hands **every input report to every open handle**, so each program also sees the
replies to the others' queries, and the firmware may answer 0.1–1.4 s later. Replies are
therefore matched to queries **by format** (`upsguard/protocol.py`), never by order. Some
`(NAK` replies show up while both programs talk at the same time (commands interleaving on
the serial side); a retry fixes it. The final service must be the only program talking
to the UPS.

## Replies

Both the Voltronic (`PI01`) and the Megatec Q1 families answer. Voltronic gives more
(UPS type, current, battery capacity and runtime, warnings), so it is the primary protocol.

| Query | Sample reply | Meaning |
|---|---|---|
| `QPI` | `(PI01` | Voltronic protocol 01 |
| `QID` | `(0000000000000000000` | serial number, not set on this OEM board |
| `QVFW` | `(VERFW:01060.09` | firmware |
| `QMD` | `(#######WPLVT3K0 ###3000 90 1/1 110 110 06 12.0` | model `WPLVT3K0`, 3000 VA, PF 0.90, 1-phase in/out, 110 V in, 110 V out, 6 batteries of 12.0 V |
| `QRI` | `(110.0 027 072.0 60.0` | rated: 110 V, 27 A, 72 V battery, 60 Hz |
| `QGS` | `(112.4 60.0 109.4 60.0 000.3 005 187.9 187.9 081.7 ---.- 027.8 100000000001` | see below |
| `QBV` | `(081.7 06 01 100 314` | battery 81.7 V, 6 batteries, 1 group, **100 %**, **314 min** estimated runtime (what ViewPower shows; it swings a lot at low load: 143–314 seen within a minute) |
| `QWS` | `(000…000` (64 bits) | warnings: none |
| `QFS` | `(14 119.7 60.0 029.7 59.9 001 058.7 169.9 177.9 081.5 026.5 01101100` | **not a real fault.** NUT notes that `QFS` returns a made-up record when no fault is active (its own test sample is this same `(14 …`). Only read `QFS` when `QGS` flags a fault. |
| `QFLAG` | `(EpbroahczDsvegfm` | settings enabled: `pbroahcz`; disabled: `svegfm` |
| `Q1` | `(112.3 112.4 109.4 009 60.0 2.27 27.8 00000001` | Megatec: in 112.3 V, out 109.4 V, load 9 %, 60 Hz, 2.27 V/cell, 27.8 °C, beeper on |
| `F` | `#110.0 027 072.0 60.0` | Megatec rating: same as `QRI` |
| `I` | `#                WPLVT3K0   01060.09  ` | Megatec info: no company name, model, firmware |

### `QGS` fields

| # | Sample | Field |
|---|---|---|
| 1 | 112.4 | input voltage (V) |
| 2 | 60.0 | input frequency (Hz) |
| 3 | 109.4 | output voltage (V) |
| 4 | 60.0 | output frequency (Hz) |
| 5 | 000.3 | output current (A) |
| 6 | 005 | load (%) |
| 7, 8 | 187.9 187.9 | positive / negative DC bus (V) |
| 9, 10 | 081.7 ---.- | positive / negative battery voltage (V; `---.-` = not available) |
| 11 | 027.8 | highest internal temperature (°C) |
| 12 | `100000000001` | status bits |

Status bits, left to right, as NUT's `nutdrv_qx_voltronic.c` reads them: 0–1 UPS type
(`10` = online), 2 utility fail, 3 battery low, 4 bypass/boost/buck active, 5 UPS fault
(only then is `QFS` meaningful), 6 unknown, 7 test in progress, 8 shutdown active,
9 beeper, 10–11 unknown. Confirmed on two real outages (2026-12-17): bit 2 went to 1
while on battery (input 0 V, `QMOD` = `B`) and back to 0 on line.

`QWS` warning bits and `QFS` fault codes are decoded with NUT's tables (`upsguard/status.py`).
`QMOD` modes: `L` line, `B` battery, `Y` bypass, `F` fault, `S` standby, `T` battery test,
`E` ECO, `C` converter, `D` shutting down, `P` power on.
`Q1`'s 8 bits are the classic Megatec ones (bit 7 = utility fail, bit 6 = battery low, …,
bit 0 = beeper on).

Listening to the link without sending anything shows ViewPower's own polling: one cycle
every ~10 s of `QGS`, `QMOD`, `QWS`, `QBV`, six commands this unit rejects with `(NAK`,
then `QFLAG`, `QMD`, `QRI` and three replies not decoded here (`(132 090`, `(63.0 57.0`,
`(116 104`, likely bypass voltage and frequency limits). UPSGuard polls `QGS`, `QBV`,
`QWS` and `QMOD` every 5 s.

## Re-running

```
.venv\Scripts\python tools\probe.py            # every known query
.venv\Scripts\python tools\probe.py QGS QBV    # only some
```

Only the read-only queries in `upsguard/transport.py` (`QUERY_COMMANDS`) can be sent;
anything else is refused before it reaches the UPS.
