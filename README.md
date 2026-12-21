# UPSGuard

Monitor leve para **nobreaks com placa Voltronic / Megatec** no Windows, substituto do
ViewPower: sem Java, sem Tomcat, sem portas de rede abertas.
*Lightweight monitor for **Voltronic / Megatec based UPS units** on Windows, a ViewPower
replacement: no Java, no Tomcat, no open network ports. [English below](#english).*

---

## Português

### O que ele faz

- Lê o nobreak pela USB, como **serviço do Windows**: funciona desde o boot, antes de alguém
  entrar no Windows.
- Avisa no **Telegram** e com uma **janela na tela**: falta e volta de energia, desligamento,
  bateria baixa, sobrecarga, temperatura, falhas, perda de comunicação, e um "monitor ativo"
  diário.
- Numa falta de energia longa **desliga o PC**: depois de um tempo em bateria, com uma
  porcentagem de bateria ou quando o nobreak avisa bateria baixa, o que vier primeiro. O Windows
  mostra uma contagem regressiva, cancelada se a energia voltar.
- Executa um **programa seu** quando o desligamento começa (por exemplo, um `.bat` que desliga um
  NAS).
- **Nunca desliga o nobreak**: o roteador e outros aparelhos ligados nele continuam funcionando
  enquanto houver bateria.
- **Carga da bateria e autonomia** são as informadas pelo próprio nobreak, como no ViewPower,
  e o "desligar com X %" usa essa mesma carga.
- Ícone na bandeja com o estado, e uma tela de configurações.
- **Tudo é ajustável** na tela de configurações (veja [Primeira configuração](#primeira-configuração)):
  os tempos de leitura, as regras de desligamento, os avisos e os limites de alerta.

### Por que trocar o ViewPower pelo UPSGuard

Comparação feita abrindo o instalador do ViewPower (`installViewPowerHTML Windows.exe`):

| | ViewPower | UPSGuard |
|---|---|---|
| O que roda no PC | **Java 11.0.7 e Tomcat 8.5.51, ambos de 2020**, 32 bits, que vêm dentro do instalador e nunca são atualizados | Python 3.12 oficial, só o necessário: cerca de 33 MB de memória para o serviço e 32 MB para o ícone |
| Download | instalador de 111 MB | zip de 15 MB |
| Onde instala | **`C:\ViewPower`**: uma pasta na raiz do `C:\` herda do Windows a permissão de **qualquer usuário alterar os arquivos**, e o serviço (`upsMonitor`) roda esses arquivos como SYSTEM, a conta com mais poder no PC | `C:\Program Files\UPSGuard`, que só administradores alteram; dados e scripts em `C:\ProgramData\UPSGuard`, também protegidos |
| Rede | servidor web na porta **15178 aberta em todas as placas de rede**: outros aparelhos da rede alcançam a página, se o firewall deixar | **nenhuma porta aberta**, nenhum servidor web |
| Onde você vê o nobreak | no navegador (`localhost:15178`) | ícone na bandeja (cor + bateria, autonomia e consumo ao passar o mouse) e uma janela de configurações |
| Avisos | e-mail | **Telegram** no celular, de graça, e janela na tela; aviso diário de que o monitor está vivo |
| Assinatura do instalador | certificado **vencido em 2024** | o `upsguard.exe` é o Python oficial, com assinatura válida da Python Software Foundation |
| Código | fechado | **aberto** (GPL-3.0): qualquer um pode ler o que ele faz |

E ainda:

- **Antes do login:** serviço do Windows desde o boot: avisa e desliga o PC mesmo sem ninguém ter entrado.
- **O nobreak:** **só lê**: os comandos que desligariam o nobreak são recusados no próprio código, então roteador e outros aparelhos ficam ligados enquanto houver bateria.
- **Segredos:** o token do Telegram fica legível só por administradores, e o programa do desligamento (ex.: desligar um NAS) só roda de uma pasta protegida.
- **Se der erro:** o Windows reinicia o serviço em 10 s e o Telegram avisa; quando o Windows desliga, a última mensagem ainda sai.

Bateria, autonomia e o "desligar com X %" seguem os mesmos números que o ViewPower usa: os
informados pelo próprio nobreak.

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

**Por que não simplesmente assinar o instalador:** a Microsoft só confia de cara em programas com
uma assinatura digital paga, que custa de cerca de US$ 120 a mais de US$ 300 **por ano** (e a
opção mais barata, da própria Microsoft, nem está disponível para pessoa física no Brasil). O
UPSGuard é gratuito, feito por um usuário para outros usuários, sem empresa por trás: pagar isso
todo ano por um programa distribuído de graça não faz sentido. O zip com o Python oficial é o jeito
de não depender de certificado, e o "Desbloquear" é o único passo a mais que isso custa.

### Primeira configuração

Menu Iniciar → **UPSGuard - Configurações**. O Windows pede permissão de administrador. Os botões
são os de sempre: **OK** salva e fecha, **Aplicar** salva e mantém a janela aberta, **Cancelar**
fecha sem salvar. O serviço passa a usar as mudanças na hora, sem reiniciar, e o log registra o
que mudou e qual usuário do Windows salvou. Os valores entre
parênteses são os padrões.

- **Aba Desligamento:**
  - **Desligar o PC** ligado ou desligado. Desligado, o UPSGuard só registra e avisa o que faria
    (bom para testar).
  - Desligar depois de **X minutos em bateria** (2), com **X % de bateria** (20) e/ou quando o
    **nobreak avisar bateria baixa** (sim): vale o que vier primeiro.
  - **Contagem regressiva** do Windows antes de desligar (60 s). Programas abertos são fechados
    sem salvar.
  - O **programa a executar** quando o desligamento começa (**Procurar...**) e quanto tempo ele
    pode levar (60 s).

    **Salve o seu `.bat` ou `.cmd` em `C:\ProgramData\UPSGuard\Scripts`**: a pasta é criada pelo
    instalador já protegida, e o **Procurar...** abre nela (menu Iniciar → **UPSGuard -
    Scripts** também). Ao copiar para lá, o Windows pede permissão de administrador. O arquivo
    roda como SYSTEM, então um arquivo que qualquer programa seu pudesse trocar daria a esse
    programa acesso total ao PC: numa pasta desprotegida (Área de Trabalho, Documentos, outro
    disco), a tela avisa e o UPSGuard se recusa a executá-lo (o Windows é desligado do mesmo
    jeito). Prefira `.bat`/`.cmd`: um `.exe` sem assinatura pode ser bloqueado pelo Controle
    Inteligente de Aplicativos do Windows.
- **Aba Avisos:**
  - **Telegram:**
    1. No Telegram, fale com o [@BotFather](https://t.me/BotFather), envie `/newbot` e copie o
       **token**.
    2. Abra o seu bot novo e envie `/start`.
    3. Cole o token no UPSGuard e clique em **Detectar chat**, depois em **Enviar teste**.

    Também dá para mudar a **primeira palavra** das mensagens (`UPS`), útil com mais de um PC no
    mesmo bot, e o **horário do "monitor ativo"** diário (09:00; vazio desliga).
  - **Janela na tela:** ligada ou desligada (ligada), e em quantos segundos ela fecha sozinha
    (0 = fica até clicar em OK).
  - **Limites:** **sobrecarga** em % de carga (90), **temperatura** do nobreak (55 °C) e por
    quanto tempo uma situação precisa durar para virar aviso (5 s), o que evita avisos por
    oscilações rápidas.
- **Aba Nobreak:**
  - **Intervalo de leitura** do nobreak (5 s).
  - Depois de quanto tempo sem resposta ele avisa **perda de comunicação** (30 s).
  - De quanto em quanto tempo grava uma linha no **histórico** (60 s). Eventos são sempre
    gravados.
  - A capacidade de cada bateria (Ah) e a potência do nobreak (W), usadas só se o nobreak não
    informar a autonomia. Os padrões são os do TS Shara UPS Senno VT 3000 (6 × 12 V 9 Ah,
    2700 W).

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
| `C:\ProgramData\UPSGuard\Data\history-AAAA-MM.csv` | o histórico (uma linha por minuto, ajustável, e cada evento) |
| `C:\ProgramData\UPSGuard\Data\shutdown_script.log` | a saída do script executado no desligamento |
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

### Nobreaks compatíveis

Desenvolvido e testado com um **TS Shara UPS Senno VT 3000** (3000 VA online, 120 V,
6 × 12 V 9 Ah; placa Voltronic, USB `0665:5161`). Outros nobreaks com a mesma ponte USB e o
protocolo Voltronic (`QPI`/`QGS`) ou Megatec (`Q1`) devem funcionar: muitas marcas usam essa
mesma placa, e o ViewPower costuma ser o programa que vem com eles. O UPSGuard usa o **driver HID
nativo do Windows**: não precisa de Zadig nem de libusb. Ele só envia **consultas de leitura**;
comandos que agem sobre o nobreak são recusados no próprio código. Detalhes do protocolo (em
inglês): [docs/protocol.md](docs/protocol.md).

**Driver USB:** não é preciso instalar nenhum. Ao ligar o cabo, o Windows reconhece o nobreak
sozinho como **"Dispositivo de Entrada USB"** (driver da Microsoft), e é por ele que o UPSGuard
lê. Se o nobreak não for encontrado, abra o **Gerenciador de Dispositivos**: o ViewPower, o
Zadig ou o programa de outro nobreak pode ter trocado o driver dele por um **libusb** (ele
aparece em "libusb-win32 devices" ou "libusbK devices"). Para voltar ao driver do Windows:
botão direito no nobreak → **Desinstalar dispositivo** → marque **Tentar remover o driver deste
dispositivo** → desligue e religue o cabo USB.

---

## English

### What it does

- Reads the UPS over USB as a **Windows service**, from boot, before anyone logs in.
- Alerts on **Telegram** and with an **on-screen window**: power failure and return, shutdown,
  battery low, overload, temperature, faults, lost communication, and a daily "monitor active".
- On a long power failure it **shuts the PC down**: after some time on battery, at a battery
  percentage or when the UPS reports battery low, whichever comes first. Windows shows a
  countdown, which is cancelled if power returns.
- Runs **a program of yours** when the shutdown starts (for example a `.bat` that shuts a NAS
  down).
- **Never turns the UPS off**: the router and anything else on it stay powered as long as the
  battery lasts.
- **Battery charge and runtime** are the ones the UPS itself reports, as in ViewPower, and
  "shut down at X %" uses that same charge.
- Tray icon with the current state, and a settings window.
- **Everything is adjustable** in the settings window (see [First setup](#first-setup)): polling
  times, shutdown rules, alerts and alert limits.

### Why switch from ViewPower to UPSGuard

Compared by opening ViewPower's installer (`installViewPowerHTML Windows.exe`):

| | ViewPower | UPSGuard |
|---|---|---|
| What runs on the PC | **Java 11.0.7 and Tomcat 8.5.51, both from 2020**, 32-bit, shipped inside the installer and never updated | the official Python 3.12, only what is needed: about 33 MB of memory for the service and 32 MB for the icon |
| Download | 111 MB installer | 15 MB zip |
| Where it installs | **`C:\ViewPower`**: a folder at the root of `C:\` inherits from Windows the right for **any user to change its files**, and the service (`upsMonitor`) runs those files as SYSTEM, the most powerful account on the PC | `C:\Program Files\UPSGuard`, which only administrators can change; data and scripts in `C:\ProgramData\UPSGuard`, also protected |
| Network | a web server on port **15178, open on every network adapter**: other devices on the network can reach the page if the firewall lets them | **no open port**, no web server |
| Where you see the UPS | in the browser (`localhost:15178`) | tray icon (colour, plus battery, runtime and load on hover) and a settings window |
| Alerts | e-mail | **Telegram** on your phone, free, and an on-screen window; a daily "monitor is alive" message |
| Installer signature | certificate **expired in 2024** | `upsguard.exe` is the official Python, with a valid Python Software Foundation signature |
| Code | closed | **open** (GPL-3.0): anyone can read what it does |

And also:

- **Before logon:** a Windows service from boot: it alerts and shuts the PC down even when nobody has logged on.
- **The UPS:** **read-only**: commands that would turn the UPS off are refused in the code, so the router and other devices stay on while the battery lasts.
- **Secrets:** the Telegram token is readable by administrators only, and the shutdown program (e.g. to shut down a NAS) only runs from a protected folder.
- **When something fails:** Windows restarts the service within 10 s and Telegram tells you; when Windows shuts down, the last message still goes out.

Battery charge, runtime and "shut down at X %" use the same figures ViewPower uses: the ones the
UPS itself reports.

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

**Why not just sign the installer:** Microsoft only trusts programs with a paid code signature
right away, and that costs from about US$ 120 to over US$ 300 **a year** (the cheapest option,
Microsoft's own, is not even available to individuals in most countries). UPSGuard is free, made
by a user for other users, with no company behind it: paying that every year for a program given
away for free makes no sense. The zip with the official Python avoids needing a certificate, and
"Unblock" is the only extra step it costs.

### First setup

Start menu → **UPSGuard - Settings** (asks for administrator rights). **OK** saves and closes,
**Apply** saves and keeps the window open, **Cancel** closes without saving. The service picks up
changes at once, without a restart, and the log records what changed and which Windows user saved
it. Defaults are in brackets.

- **Shutdown tab:**
  - **Shut the PC down** on or off. Off, UPSGuard only logs and tells you what it would do (good
    for testing).
  - Shut down after **X minutes on battery** (2), at **X % battery** (20) and/or when the **UPS
    reports battery low** (yes): whichever comes first.
  - Windows' **countdown** before shutting down (60 s). Open programs are closed without saving.
  - The **program to run** when the shutdown starts (**Browse...**) and how long it may take
    (60 s).

    **Save your `.bat` or `.cmd` in `C:\ProgramData\UPSGuard\Scripts`**: the installer creates
    it already protected, and **Browse...** opens there (also Start menu → **UPSGuard -
    Scripts**). Copying a file there asks for administrator rights. The file runs as SYSTEM, so
    a file any of your programs could replace would give that program full control of the PC: in
    an unprotected folder (Desktop, Documents, another drive) the window warns you and UPSGuard
    refuses to run it (Windows is still shut down). Prefer `.bat`/`.cmd`: an unsigned `.exe` may
    be blocked by Windows' Smart App Control.
- **Alerts tab:**
  - **Telegram:**
    1. In Telegram, message [@BotFather](https://t.me/BotFather), send `/newbot` and copy the
       **token**.
    2. Open your new bot and send `/start`.
    3. Paste the token into UPSGuard and click **Detect chat**, then **Send test**.

    You can also change the **first word** of the messages (`UPS`), useful with several PCs on
    one bot, and the time of the daily **"monitor active"** message (09:00; empty turns it off).
  - **On-screen window:** on or off (on), and after how many seconds it closes by itself
    (0 = stays until you click OK).
  - **Limits:** **overload** as % of load (90), UPS **temperature** (55 °C), and how long a
    condition must last before it is reported (5 s), which avoids alerts for brief glitches.
- **UPS tab:**
  - How often the UPS is **read** (5 s).
  - After how long without a reply it reports **lost communication** (30 s).
  - How often a row is written to the **history** (60 s). Events are always recorded.
  - The capacity of each battery (Ah) and the UPS rating (W), used only if the UPS gives no
    runtime. The defaults match the TS Shara UPS Senno VT 3000 (6 × 12 V 9 Ah, 2700 W).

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
| `C:\ProgramData\UPSGuard\Data\history-YYYY-MM.csv` | history (one row a minute, adjustable, plus every event) |
| `C:\ProgramData\UPSGuard\Data\shutdown_script.log` | output of the script run at shutdown |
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

### Supported UPS units

Developed and tested on a **TS Shara UPS Senno VT 3000** (3000 VA online, 120 V, 6 × 12 V 9 Ah;
Voltronic board, USB `0665:5161`). Other units with the same USB bridge and the Voltronic
(`QPI`/`QGS`) or Megatec (`Q1`) protocol should work: many brands use this same board, and
ViewPower is usually the program that comes with them. UPSGuard uses the **native Windows HID
driver**: no Zadig, no libusb. It only sends **read-only** queries; commands that act on the UPS
are refused in the code. Protocol notes: [docs/protocol.md](docs/protocol.md).

**USB driver:** none to install. When the cable is plugged in, Windows recognizes the UPS by
itself as a **"USB Input Device"** (Microsoft's driver), and that is what UPSGuard reads
through. If the UPS is not found, open **Device Manager**: ViewPower, Zadig or another UPS's
software may have replaced its driver with **libusb** (it shows under "libusb-win32 devices" or
"libusbK devices"). To go back to the Windows driver: right-click the UPS → **Uninstall device**
→ tick **Attempt to remove the driver for this device** → unplug and plug the USB cable back in.

---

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
