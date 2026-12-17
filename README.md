# UPSGuard

Lightweight monitor for **Voltronic / Megatec based UPS units** on Windows, a replacement for
ViewPower: no Java, no Tomcat, no open network ports.

Monitor leve para **nobreaks com placa Voltronic / Megatec** no Windows, substituto do
ViewPower: sem Java, sem Tomcat, sem portas de rede abertas.

> **Status: early development.** The monitor runs in the foreground; shutdown actions are dry
> run only, and the Windows service comes later.
> **Situação: em desenvolvimento.** O monitor roda em primeiro plano; as ações de desligamento
> ainda são simuladas, e o serviço do Windows vem depois.

## Hardware

Developed on a TS Shara 3 kVA online UPS (Voltronic OEM board, USB `0665:5161`). Other units
with the same USB bridge and the Voltronic `QPI`/`QGS` or Megatec `Q1` protocol should work.
It talks to the UPS through the **native Windows HID driver**: no Zadig, no libusb.

Desenvolvido com um nobreak TS Shara 3 kVA on-line (placa OEM Voltronic, USB `0665:5161`).
Outros modelos com a mesma ponte USB e o protocolo Voltronic ou Megatec devem funcionar.
Usa o **driver HID nativo do Windows**: sem Zadig, sem libusb.

## Planned / Planejado

- Windows service, starts before logon / serviço do Windows, ativo antes do logon
- Telegram and desktop alerts (power loss, return, low battery, faults, lost communication,
  daily heartbeat) / alertas no Telegram e na área de trabalho
- Shutdown actions (run a script after X minutes on battery, shut the PC down)
  / ações de desligamento
- `status --watch` CLI; tray icon later / CLI `status --watch`; ícone na bandeja depois

## Usage / Uso

```
py -3 -m venv .venv
.venv\Scripts\pip install -r requirements.txt
copy config.example.toml config.toml     # then edit: Telegram token, chat id, thresholds

.venv\Scripts\python -m upsguard status --config config.toml [--watch]
.venv\Scripts\python -m upsguard test-notify --config config.toml
.venv\Scripts\python -m upsguard run --config config.toml
```

Default thresholds: the PC shutdown starts after 2 min on battery, at 20 % battery, or when the
UPS flags low battery, whichever comes first. The UPS itself is never turned off, so other
equipment on it (e.g. the internet router) stays powered as long as the battery lasts.

Limites padrão: o desligamento do PC começa após 2 min em bateria, com 20 % de bateria ou quando
o nobreak sinaliza bateria baixa, o que vier primeiro. O nobreak nunca é desligado, então outros
equipamentos nele (como o roteador) continuam ligados enquanto houver bateria.

Tests / testes: `.venv\Scripts\pip install -r requirements-dev.txt` and `.venv\Scripts\python -m pytest`.

## Protocol discovery / Descoberta do protocolo

```
.venv\Scripts\python tools\probe.py
```

The probe only sends **read-only** queries; action commands are refused in code.
Findings: [docs/protocol.md](docs/protocol.md).

O probe só envia consultas **somente leitura**; comandos de ação são recusados no código.

## Credits / Créditos

Protocol knowledge from [Network UPS Tools](https://networkupstools.org/) (`nutdrv_qx`, `cypress`
and `voltronic` subdrivers). USB access through [hidapi](https://github.com/trezor/cython-hidapi).

## License / Licença

GPL-3.0. See [LICENSE](LICENSE).
