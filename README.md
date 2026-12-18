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
- **Carga da bateria e autonomia** são as informadas pelo próprio nobreak, como no ViewPower,
  e o "desligar com X %" usa essa mesma carga.
- Ícone na bandeja com o estado, e uma tela de configurações.

### Instalação

1. **Desinstale o ViewPower**, se estiver instalado: dois programas não devem cuidar do mesmo
   nobreak.
2. Baixe o `UPSGuard-x.y.z.zip` na página
   [Releases](https://github.com/MarcSant71/UPSGuard/releases).
3. **Desbloqueie o zip:** botão direito no zip → **Propriedades** → marque **Desbloquear** (lá
   embaixo, na aba Geral) → **OK**. Sem isso, o Controle Inteligente de Aplicativos do Windows 11
   bloqueia o instalador, porque tudo o que sai do zip fica marcado como "baixado da internet".
   Depois, botão direito no zip → **Extrair tudo**. (Extraindo com o 7-Zip, o passo de
   desbloquear não é necessário.)
4. Na pasta extraída, dê dois cliques em **`Instalar - Install.cmd`** e aceite o pedido de
   administrador do Windows. Na primeira instalação ele pergunta o idioma.
5. No fim, responda **Sim** para abrir as configurações.

O instalador põe o programa em `C:\Program Files\UPSGuard`, instala e inicia o serviço, liga o
ícone da bandeja para todos os usuários, cria os atalhos no menu Iniciar e a entrada em
Configurações → Aplicativos. Depois, a pasta extraída e o zip podem ser apagados.

**Para atualizar**, faça o mesmo com o zip da versão nova: a configuração e o idioma são mantidos.
A versão 0.1.x (instalador `.exe`) é atualizada do mesmo jeito, e o que ela deixou é removido.

**Por que um zip e não um instalador `.exe`:** o Windows 11 com o **Controle Inteligente de
Aplicativos** bloqueia programas sem assinatura digital paga que a Microsoft ainda não conhece, e
um instalador ou programa novo do UPSGuard seria um deles a cada versão. No zip, os programas
`upsguard.exe` e `upsguardw.exe` são o **Python oficial** (python.org), assinado pela Python
Software Foundation, só com outro nome; o UPSGuard em si são arquivos `.py`, como o ViewPower é
feito de arquivos Java rodando no Java. Com o zip desbloqueado (passo 3), nada é bloqueado.

### Primeira configuração

Menu Iniciar → **UPSGuard - Configurações**. O Windows pede permissão de administrador. Os botões
são os de sempre: **OK** salva e fecha, **Aplicar** salva e mantém a janela aberta, **Cancelar**
fecha sem salvar. O serviço passa a usar as mudanças na hora, sem reiniciar.

- **Desligamento:** as regras acima e o programa a executar (**Procurar...**). **Salve o seu
  `.bat` ou `.cmd` em `C:\ProgramData\UPSGuard\Scripts`**: a pasta é criada pelo instalador já
  protegida, e o **Procurar...** abre nela (menu Iniciar → **UPSGuard - Scripts** também). Ao
  copiar para lá, o Windows pede permissão de administrador. O arquivo roda como SYSTEM, então
  um arquivo que qualquer programa seu pudesse trocar daria a esse programa acesso total ao PC:
  numa pasta desprotegida (Área de Trabalho, Documentos, outro disco), a tela avisa e o UPSGuard
  se recusa a executá-lo (o Windows é desligado do mesmo jeito). Prefira `.bat`/`.cmd`: um `.exe`
  sem assinatura pode ser bloqueado pelo Controle Inteligente de Aplicativos do Windows.
- **Avisos → Telegram:**
  1. No Telegram, fale com o [@BotFather](https://t.me/BotFather), envie `/newbot` e copie o
     **token**.
  2. Abra o seu bot novo e envie `/start`.
  3. Cole o token no UPSGuard e clique em **Detectar chat**, depois em **Enviar teste**.
- **Nobreak:** a capacidade de cada bateria (Ah) e a potência do nobreak (W), usadas só se o
  nobreak não informar a autonomia. Os padrões são os do TS Shara UPS Senno VT 3000
  (6 × 12 V 9 Ah, 2700 W).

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
| `C:\ProgramData\UPSGuard\Data\config.toml` | a configuração. Só administradores leem: ela guarda o token do Telegram |
| `C:\ProgramData\UPSGuard\Data\upsguard.log` | o log |
| `C:\ProgramData\UPSGuard\Data\history-AAAA-MM.csv` | o histórico (uma linha por minuto e cada evento) |
| `C:\ProgramData\UPSGuard\Data\nas_shutdown.log` | a saída do programa executado no desligamento |
| `C:\ProgramData\UPSGuard\Scripts` | o seu programa para o desligamento (`.bat`, `.cmd`) |

Todas as opções, inclusive as que não aparecem na tela, estão explicadas em
[config.example.toml](config.example.toml).

### Desinstalar

Configurações do Windows → Aplicativos → **UPSGuard** → Desinstalar, ou menu Iniciar →
**Desinstalar o UPSGuard**. O serviço, o ícone, os atalhos e o programa são removidos. No fim, o desinstalador pergunta se também deve apagar
`C:\ProgramData\UPSGuard` (configuração, log, histórico e scripts).

### Linha de comando

Num terminal, em `C:\Program Files\UPSGuard` (o `-m upsguard` vem sempre depois de
`upsguard.exe`, porque o programa é o Python oficial):

```
.\upsguard.exe -m upsguard status [--watch]    estado do nobreak (lido do serviço)
.\upsguard.exe -m upsguard test-notify         mensagem de teste no Telegram e na tela (administrador)
.\upsguard.exe -m upsguard service status      estado do serviço
.\upsguard.exe -m upsguard service reload      recarrega a configuração (administrador)
.\upsguard.exe -m upsguard settings            abre a tela de configurações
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
- **Battery charge and runtime** are the ones the UPS itself reports, as in ViewPower, and
  "shut down at X %" uses that same charge.
- Tray icon with the current state, and a settings window.

### Installing

1. **Uninstall ViewPower** if it is installed: two programs should not manage the same UPS.
2. Download `UPSGuard-x.y.z.zip` from
   [Releases](https://github.com/MarcSant71/UPSGuard/releases).
3. **Unblock the zip:** right-click it → **Properties** → tick **Unblock** (at the bottom of the
   General tab) → **OK**. Otherwise Windows 11's Smart App Control blocks the installer, because
   everything extracted from the zip is marked as "downloaded from the internet". Then
   right-click the zip → **Extract All**. (Extracting with 7-Zip does not need the unblock step.)
4. In the extracted folder, double-click **`Instalar - Install.cmd`** and accept Windows'
   administrator prompt. The first time, it asks for the language.
5. At the end, answer **Yes** to open the settings.

The installer puts the program in `C:\Program Files\UPSGuard`, installs and starts the service,
starts the tray icon for every user, and creates the Start menu shortcuts and the entry in
Settings → Apps. The extracted folder and the zip can be deleted afterwards.

**To update**, do the same with the new version's zip: the settings and the language are kept.
Version 0.1.x (`.exe` installer) is updated the same way, and what it left behind is removed.

**Why a zip and not a setup `.exe`:** Windows 11's **Smart App Control** blocks programs without
a paid code signature that Microsoft does not know yet, and every new UPSGuard installer or
program would be one. In the zip, `upsguard.exe` and `upsguardw.exe` are the **official Python**
(python.org), signed by the Python Software Foundation, only renamed; UPSGuard itself is `.py`
files, just as ViewPower is Java files run by Java. With the zip unblocked (step 3),
nothing is blocked.

### First setup

Start menu → **UPSGuard - Settings** (asks for administrator rights). **OK** saves and closes,
**Apply** saves and keeps the window open, **Cancel** closes without saving. The service picks up
changes at once, without a restart.

- **Shutdown:** the rules above and the program to run (**Browse...**). **Save your `.bat` or
  `.cmd` in `C:\ProgramData\UPSGuard\Scripts`**: the installer creates it already protected,
  and **Browse...** opens there (also Start menu → **UPSGuard - Scripts**). Copying a file there
  asks for administrator rights. The file runs as SYSTEM, so a file any of your programs could
  replace would give that program full control of the PC: in an unprotected folder (Desktop,
  Documents, another drive) the window warns you and UPSGuard refuses to run it (Windows is still
  shut down). Prefer `.bat`/`.cmd`: an unsigned `.exe` may be blocked by Windows' Smart App
  Control.
- **Alerts → Telegram:**
  1. In Telegram, message [@BotFather](https://t.me/BotFather), send `/newbot` and copy the
     **token**.
  2. Open your new bot and send `/start`.
  3. Paste the token into UPSGuard and click **Detect chat**, then **Send test**.
- **UPS:** the capacity of each battery (Ah) and the UPS rating (W), used only if the UPS gives
  no runtime. The defaults match the TS Shara UPS Senno VT 3000 (6 × 12 V 9 Ah, 2700 W).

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
| `C:\ProgramData\UPSGuard\Data\config.toml` | the settings. Only administrators can read it: it holds the Telegram token |
| `C:\ProgramData\UPSGuard\Data\upsguard.log` | the log |
| `C:\ProgramData\UPSGuard\Data\history-YYYY-MM.csv` | history (one row a minute, plus every event) |
| `C:\ProgramData\UPSGuard\Data\nas_shutdown.log` | output of the program run at shutdown |
| `C:\ProgramData\UPSGuard\Scripts` | your program for the shutdown (`.bat`, `.cmd`) |

Every option, including those not in the window, is explained in
[config.example.toml](config.example.toml).

### Uninstalling

Windows Settings → Apps → **UPSGuard** → Uninstall, or Start menu → **Uninstall UPSGuard**.
The service, the icon, the shortcuts and the program are removed. At the end you are asked whether to delete `C:\ProgramData\UPSGuard` too (settings, log,
history, scripts).

### Command line

In a terminal, in `C:\Program Files\UPSGuard` (`-m upsguard` always follows `upsguard.exe`,
because the program is the official Python):

```
.\upsguard.exe -m upsguard status [--watch]    UPS status (as the service sees it)
.\upsguard.exe -m upsguard test-notify         Telegram and on-screen test message (administrator)
.\upsguard.exe -m upsguard service status      service state
.\upsguard.exe -m upsguard service reload      reload the settings (administrator)
.\upsguard.exe -m upsguard settings            open the settings window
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

Python 3.12.10 from python.org on Windows (3.10+ works for the code; the build uses the
embeddable Python of the same version and copies Tcl/Tk from the full one).

```
py -3.12 -m venv .venv
.venv\Scripts\pip install -r requirements-dev.txt
.venv\Scripts\python -m pytest

# run the monitor in the foreground with a local config (stop the service first)
copy config.example.toml config.toml
.venv\Scripts\python -m upsguard run --config config.toml

# protocol discovery (read-only)
.venv\Scripts\python tools\probe.py

# build dist\embedded\ (the program folder) and dist\UPSGuard-x.y.z.zip
.\packaging\build.ps1

# install that build, as the zip's "Instalar - Install.cmd" does (asks for administrator rights)
dist\embedded\upsguard.exe -m upsguard setup
```

GitHub Actions runs the same build on every push (`.github/workflows/build.yml`). The tray icons
are drawn by `tools\make_icons.py`.

## Credits

Protocol knowledge from [Network UPS Tools](https://networkupstools.org/) (`nutdrv_qx`, `cypress`
and `voltronic` subdrivers). USB access through [hidapi](https://github.com/trezor/cython-hidapi).
Windows service and tray through [pywin32](https://github.com/mhammond/pywin32). Runs on the
[embeddable Python](https://docs.python.org/3/using/windows.html#the-embeddable-package) from
python.org.

## License

GPL-3.0. See [LICENSE](LICENSE).
