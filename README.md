# UPSGuard

Monitor leve para **nobreaks com placa Voltronic / Megatec** no Windows, substituto do
ViewPower: sem Java, sem Tomcat, sem portas de rede abertas.
*Lightweight monitor for **Voltronic / Megatec based UPS units** on Windows, a ViewPower
replacement: no Java, no Tomcat, no open network ports. [English below](#english).*

---

## Português

### O que ele faz

- Lê o nobreak pela USB a cada 5 s, como **serviço do Windows**: funciona desde o boot, antes de
  alguém entrar no Windows.
- Avisa no **Telegram** e com uma **janela na tela**: falta e volta de energia, desligamento,
  bateria baixa, sobrecarga, temperatura, falhas, perda de comunicação, e um "monitor ativo"
  diário.
- Numa falta de energia longa **desliga o PC**: depois de 2 min em bateria, com 20 % de bateria
  ou quando o nobreak avisa bateria baixa, o que vier primeiro. O Windows mostra uma contagem de
  60 s, cancelada se a energia voltar.
- Executa um **programa seu** quando o desligamento começa (por exemplo, um `.bat` que desliga um
  NAS).
- **Nunca desliga o nobreak**: o roteador e outros aparelhos ligados nele continuam funcionando
  enquanto houver bateria.
- **Estima a carga e a autonomia** pela tensão das baterias. A porcentagem que esses nobreaks
  informam não é confiável (cai de 99 % para 71 % em 45 s com 4 % de carga).
- Ícone na bandeja com o estado, e uma tela de configurações.

### Instalação

1. **Desinstale o ViewPower**, se estiver instalado: dois programas não devem cuidar do mesmo
   nobreak.
2. Baixe o `UPSGuard-Setup-x.y.z.exe` na página
   [Releases](https://github.com/MarcSant71/UPSGuard/releases) e dê dois cliques.
3. **Aviso do SmartScreen:** o instalador não tem assinatura digital paga, então o Windows
   pode mostrar "O Windows protegeu o computador". Clique em **Mais informações → Executar assim
   mesmo**. O código está todo aqui no GitHub, e o instalador é gerado a partir dele.
4. Avançar, Avançar, Concluir. Deixe marcada a opção **Abrir as configurações** no fim.

O instalador põe o programa em `C:\Program Files\UPSGuard`, instala e inicia o serviço, e liga o
ícone da bandeja para todos os usuários. Para atualizar, rode a versão nova por cima: a
configuração é mantida.

### Primeira configuração

Menu Iniciar → **UPSGuard - Configurações**. O Windows pede permissão de administrador. Os botões
são os de sempre: **OK** salva e fecha, **Aplicar** salva e mantém a janela aberta, **Cancelar**
fecha sem salvar. O serviço passa a usar as mudanças na hora, sem reiniciar.

- **Desligamento:** as regras acima e o programa a executar (**Procurar...**). O arquivo precisa
  estar numa pasta que só administradores conseguem alterar, como `C:\ProgramData\Scripts`. Ele
  roda como SYSTEM, então um arquivo que qualquer programa seu pudesse trocar daria a esse
  programa acesso total ao PC. A tela avisa, e o UPSGuard se recusa a executar um arquivo
  desprotegido (o Windows é desligado do mesmo jeito).
- **Avisos → Telegram:**
  1. No Telegram, fale com o [@BotFather](https://t.me/BotFather), envie `/newbot` e copie o
     **token**.
  2. Abra o seu bot novo e envie `/start`.
  3. Cole o token no UPSGuard e clique em **Detectar chat**, depois em **Enviar teste**.
- **Nobreak:** a capacidade de cada bateria (Ah) e a potência do nobreak (W), usadas na
  estimativa de autonomia. Os padrões são os do TS Shara UPS Senno VT 3000 (6 × 12 V 9 Ah, 2700 W).

### Ícone na bandeja

| Cor | Significa |
|---|---|
| Verde | rede elétrica OK |
| Âmbar | falta de energia (usando a bateria) ou aviso do nobreak |
| Vermelho | desligando o PC |
| Cinza | serviço parado, sem dados ou sem comunicação com o nobreak |

Passe o mouse para ver a bateria, a autonomia e a carga. O menu tem Status, Configurações, o log
e a pasta de dados. No Windows 11 um ícone novo começa escondido na setinha **^**: arraste-o para
a barra se quiser vê-lo sempre.

### Onde ficam as coisas

| Pasta | Conteúdo |
|---|---|
| `C:\Program Files\UPSGuard` | o programa |
| `C:\ProgramData\UPSGuard\config.toml` | a configuração. Só administradores leem: ela guarda o token do Telegram |
| `C:\ProgramData\UPSGuard\upsguard.log` | o log |
| `C:\ProgramData\UPSGuard\history-AAAA-MM.csv` | o histórico (uma linha por minuto e cada evento) |
| `C:\ProgramData\UPSGuard\nas_shutdown.log` | a saída do programa executado no desligamento |

Todas as opções, inclusive as que não aparecem na tela, estão explicadas em
[config.example.toml](config.example.toml).

### Desinstalar

Configurações do Windows → Aplicativos → **UPSGuard** → Desinstalar. O serviço, o ícone e os
atalhos são removidos. No fim, o desinstalador pergunta se também deve apagar
`C:\ProgramData\UPSGuard` (configuração, log e histórico).

### Linha de comando

`upsguard.exe` fica em `C:\Program Files\UPSGuard`:

```
upsguard status [--watch]       estado do nobreak (lido do serviço)
upsguard test-notify            mensagem de teste no Telegram e na tela (administrador)
upsguard service status         estado do serviço
upsguard service reload         recarrega a configuração (administrador)
upsguard settings               abre a tela de configurações
```

---

## English

### What it does

- Reads the UPS over USB every 5 s as a **Windows service**, from boot, before anyone logs in.
- Alerts on **Telegram** and with an **on-screen window**: power failure and return, shutdown,
  battery low, overload, temperature, faults, lost communication, and a daily "monitor active".
- On a long power failure it **shuts the PC down**: after 2 min on battery, at 20 % battery or
  when the UPS reports battery low, whichever comes first. Windows shows a 60 s countdown, which
  is cancelled if power returns.
- Runs **a program of yours** when the shutdown starts (for example a `.bat` that shuts a NAS
  down).
- **Never turns the UPS off**: the router and anything else on it stay powered as long as the
  battery lasts.
- **Estimates the charge and runtime** from the battery voltage. The percentage these UPS units
  report is unreliable (99 % to 71 % in 45 s at 4 % load).
- Tray icon with the current state, and a settings window.

### Installing

1. **Uninstall ViewPower** if it is installed: two programs should not manage the same UPS.
2. Download `UPSGuard-Setup-x.y.z.exe` from
   [Releases](https://github.com/MarcSant71/UPSGuard/releases) and double-click it.
3. **SmartScreen:** the installer has no paid code-signing certificate, so Windows may say
   "Windows protected your PC". Click **More info → Run anyway**. All the code is here on GitHub,
   and the installer is built from it.
4. Next, Next, Finish. Leave **Open the settings** ticked at the end.

The installer puts the program in `C:\Program Files\UPSGuard`, installs and starts the service,
and starts the tray icon for every user. To update, run the new version over it: the settings
are kept.

### First setup

Start menu → **UPSGuard - Settings** (asks for administrator rights). **OK** saves and closes,
**Apply** saves and keeps the window open, **Cancel** closes without saving. The service picks up
changes at once, without a restart.

- **Shutdown:** the rules above and the program to run (**Browse...**). It must be in a folder
  only administrators can change, such as `C:\ProgramData\Scripts`. It runs as SYSTEM, so a file
  any of your programs could replace would give that program full control of the PC. The window
  warns you, and UPSGuard refuses to run an unprotected file (Windows is still shut down).
- **Alerts → Telegram:**
  1. In Telegram, message [@BotFather](https://t.me/BotFather), send `/newbot` and copy the
     **token**.
  2. Open your new bot and send `/start`.
  3. Paste the token into UPSGuard and click **Detect chat**, then **Send test**.
- **UPS:** the capacity of each battery (Ah) and the UPS rating (W), used for the runtime
  estimate. The defaults match the TS Shara UPS Senno VT 3000 (6 × 12 V 9 Ah, 2700 W).

### Tray icon

| Colour | Meaning |
|---|---|
| Green | mains power OK |
| Amber | power failure (on battery) or a UPS warning |
| Red | shutting the PC down |
| Grey | service stopped, no data, or no communication with the UPS |

Hover over it for the battery, runtime and load. Its menu has Status, Settings, the log and the
data folder. On Windows 11 a new icon starts hidden under the **^** arrow: drag it to the taskbar
to keep it visible.

### Where things are

| Folder | Contents |
|---|---|
| `C:\Program Files\UPSGuard` | the program |
| `C:\ProgramData\UPSGuard\config.toml` | the settings. Only administrators can read it: it holds the Telegram token |
| `C:\ProgramData\UPSGuard\upsguard.log` | the log |
| `C:\ProgramData\UPSGuard\history-YYYY-MM.csv` | history (one row a minute, plus every event) |
| `C:\ProgramData\UPSGuard\nas_shutdown.log` | output of the program run at shutdown |

Every option, including those not in the window, is explained in
[config.example.toml](config.example.toml).

### Uninstalling

Windows Settings → Apps → **UPSGuard** → Uninstall. The service, the icon and the shortcuts are
removed. At the end you are asked whether to delete `C:\ProgramData\UPSGuard` too (settings, log,
history).

### Command line

`upsguard.exe` is in `C:\Program Files\UPSGuard`:

```
upsguard status [--watch]       UPS status (as the service sees it)
upsguard test-notify            Telegram and on-screen test message (administrator)
upsguard service status         service state
upsguard service reload         reload the settings (administrator)
upsguard settings               open the settings window
```

---

## Hardware

Developed on a **TS Shara UPS Senno VT 3000** (3000 VA online, 120 V, 6 × 12 V 9 Ah; Voltronic
OEM board, USB `0665:5161`). Other units with the same USB bridge and the Voltronic `QPI`/`QGS`
or Megatec `Q1` protocol should work. UPSGuard uses the **native Windows HID driver**: no Zadig,
no libusb. It only sends **read-only** queries; commands that act on the UPS are refused in the
code. Protocol notes: [docs/protocol.md](docs/protocol.md).

*Desenvolvido com um TS Shara UPS Senno VT 3000. Outros nobreaks com a mesma ponte USB e o
protocolo Voltronic ou Megatec devem funcionar. O UPSGuard só envia consultas de leitura.*

## Development

Python 3.12 on Windows (3.10+ works for the code; building needs Tcl/Tk, which the python.org
installer includes).

```
py -3.12 -m venv .venv
.venv\Scripts\pip install -r requirements-dev.txt
.venv\Scripts\python -m pytest

# run the monitor in the foreground with a local config (stop the service first)
copy config.example.toml config.toml
.venv\Scripts\python -m upsguard run --config config.toml

# protocol discovery (read-only)
.venv\Scripts\python tools\probe.py

# build dist\upsguard\ and dist\UPSGuard-Setup-x.y.z.exe (needs Inno Setup 6:
#   winget install --id JRSoftware.InnoSetup --exact)
.\packaging\build.ps1
```

`packaging\install-dev.ps1` (administrator) installs a build as the service without the
installer. The tray icons are drawn by `tools\make_icons.py`.

## Credits

Protocol knowledge from [Network UPS Tools](https://networkupstools.org/) (`nutdrv_qx`, `cypress`
and `voltronic` subdrivers). USB access through [hidapi](https://github.com/trezor/cython-hidapi).
Windows service and tray through [pywin32](https://github.com/mhammond/pywin32). Installer made
with [Inno Setup](https://jrsoftware.org/isinfo.php).

## License

GPL-3.0. See [LICENSE](LICENSE).
