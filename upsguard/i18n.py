"""Window texts in Portuguese (Brazil) and English, chosen from the Windows display language."""

from __future__ import annotations

import ctypes
import os

PT = {
    "title": "UPSGuard - Configurações",
    "tab_shutdown": "Desligamento",
    "tab_alerts": "Avisos",
    "tab_ups": "Nobreak",
    "enabled": "Desligar o PC numa falta de energia longa",
    "enabled_hint": "Desmarcado: só avisa e registra o que faria (teste).",
    "on_battery_minutes": "Desligar depois de (minutos em bateria)",
    "min_battery_percent": "...ou com a bateria em (%)",
    "on_low_battery_flag": "...ou quando o nobreak avisar bateria baixa",
    "warning_seconds": "Contagem do Windows antes de desligar (s)",
    "ups_never_off": "O nobreak nunca é desligado: roteador e outros aparelhos continuam ligados.",
    "script_frame": "Programa a executar quando o desligamento começar (opcional)",
    "script": "Arquivo (.bat, .cmd, .exe)",
    "browse": "Procurar...",
    "clear": "Limpar",
    "nas_timeout": "Tempo máximo de execução (s)",
    "script_ok": "OK: só administradores podem alterar este arquivo.",
    "script_warn": "Não será executado: {problem}. Salve-o em C:\\ProgramData\\UPSGuard\\Scripts.",
    "script_none": "Nenhum programa: só o Windows é desligado.",
    "telegram_frame": "Telegram",
    "bot_token": "Token do bot",
    "show": "Mostrar",
    "chat_id": "Chat id",
    "detect": "Detectar chat",
    "detect_hint": "Envie /start para o seu bot no Telegram e clique em Detectar chat.",
    "prefix": "Prefixo das mensagens",
    "heartbeat_time": "Aviso diário \"monitor ativo\" (HH:MM, vazio: nenhum)",
    "send_test": "Enviar teste",
    "desktop_frame": "Aviso na tela",
    "desktop_enabled": "Mostrar janela de aviso nos eventos importantes",
    "desktop_timeout": "Fechar sozinha depois de (s, 0: só no OK)",
    "alerts_frame": "Alarmes",
    "overload_percent": "Carga alta acima de (%)",
    "overtemp_celsius": "Temperatura alta acima de (°C)",
    "confirm_seconds": "Confirmar uma condição por (s)",
    "ups_frame": "Leitura",
    "poll_interval": "Ler o nobreak a cada (s)",
    "comm_lost_after": "Avisar perda de comunicação depois de (s)",
    "history_interval": "Gravar o histórico a cada (s)",
    "battery_frame": "Baterias (só se o nobreak não informar a autonomia)",
    "capacity_ah": "Capacidade de cada bateria (Ah)",
    "rated_watts": "Potência do nobreak (W)",
    "ok": "OK",
    "apply": "Aplicar",
    "cancel": "Cancelar",
    "service_state": "Serviço: {state}",
    "state_running": "rodando",
    "state_stopped": "parado",
    "state_none": "não instalado",
    "saved": "Configurações salvas.",
    "saved_reloaded": "Configurações aplicadas ao serviço.",
    "saved_not_running": "Configurações salvas. O serviço não está rodando: elas valem quando ele iniciar.",
    "invalid_number": "{field}: número inválido.",
    "error": "Erro",
    "need_admin": "As configurações só podem ser alteradas por um administrador.",
    "working": "Aguarde...",
    "test_sent": "Mensagem de teste enviada.",
    "test_failed": "Falha ao enviar: {error}",
    "need_token": "Preencha o token do bot.",
    "need_token_chat": "Preencha o token e o chat id.",
    "no_chats": "Nenhuma conversa encontrada. Envie /start para o bot e tente de novo.",
    "chat_found": "Chat encontrado: {name} ({id})",
    "test_message": "Mensagem de teste do UPSGuard",
    "tray_online": "Rede elétrica (On Line)",
    "tray_on_battery": "Bateria (falta de energia)",
    "tray_shutdown": "Desligando o PC (falta de energia)",
    "tray_comm_lost": "Sem comunicação com o nobreak",
    "tray_starting": "Iniciando...",
    "tray_no_service": "Serviço não instalado",
    "tray_service_stopped": "Serviço parado",
    "tray_no_data": "Sem dados do serviço",
    "tray_battery_line": "Bateria: {text}",
    "tray_charging": "carregando",
    "tray_load": "Consumo: {load}%",
    "tray_warnings": "Avisos: {warnings}",
    "menu_status": "Status",
    "menu_settings": "Configurações...",
    "menu_log": "Abrir o log",
    "menu_folder": "Abrir a pasta de dados",
    "menu_exit": "Sair do ícone (o serviço continua)",
    "status_title": "UPSGuard - Status",
    "status_input": "Entrada",
    "status_output": "Saída",
    "status_temp": "Temperatura",
    "status_bank": "Baterias",
    "status_updated": "Atualizado às {time}",
    "status_version": "UPSGuard {version}",
}

EN = {
    "title": "UPSGuard - Settings",
    "tab_shutdown": "Shutdown",
    "tab_alerts": "Alerts",
    "tab_ups": "UPS",
    "enabled": "Shut the PC down on a long power failure",
    "enabled_hint": "Unchecked: only notify and log what it would do (test).",
    "on_battery_minutes": "Shut down after (minutes on battery)",
    "min_battery_percent": "...or with the battery at (%)",
    "on_low_battery_flag": "...or when the UPS reports battery low",
    "warning_seconds": "Windows countdown before shutting down (s)",
    "ups_never_off": "The UPS is never turned off: router and other devices stay on.",
    "script_frame": "Program to run when the shutdown starts (optional)",
    "script": "File (.bat, .cmd, .exe)",
    "browse": "Browse...",
    "clear": "Clear",
    "nas_timeout": "Maximum run time (s)",
    "script_ok": "OK: only administrators can change this file.",
    "script_warn": "Will not run: {problem}. Save it in C:\\ProgramData\\UPSGuard\\Scripts.",
    "script_none": "No program: only Windows is shut down.",
    "telegram_frame": "Telegram",
    "bot_token": "Bot token",
    "show": "Show",
    "chat_id": "Chat id",
    "detect": "Detect chat",
    "detect_hint": "Send /start to your bot in Telegram, then click Detect chat.",
    "prefix": "Message prefix",
    "heartbeat_time": "Daily \"monitor active\" message (HH:MM, empty: none)",
    "send_test": "Send test",
    "desktop_frame": "On-screen alert",
    "desktop_enabled": "Show an alert window on important events",
    "desktop_timeout": "Close by itself after (s, 0: only on OK)",
    "alerts_frame": "Alarms",
    "overload_percent": "High load above (%)",
    "overtemp_celsius": "High temperature above (°C)",
    "confirm_seconds": "Confirm a condition for (s)",
    "ups_frame": "Reading",
    "poll_interval": "Read the UPS every (s)",
    "comm_lost_after": "Report lost communication after (s)",
    "history_interval": "Write history every (s)",
    "battery_frame": "Batteries (only if the UPS gives no runtime)",
    "capacity_ah": "Capacity of each battery (Ah)",
    "rated_watts": "UPS rated power (W)",
    "ok": "OK",
    "apply": "Apply",
    "cancel": "Cancel",
    "service_state": "Service: {state}",
    "state_running": "running",
    "state_stopped": "stopped",
    "state_none": "not installed",
    "saved": "Settings saved.",
    "saved_reloaded": "Settings applied to the service.",
    "saved_not_running": "Settings saved. The service is not running: they apply when it starts.",
    "invalid_number": "{field}: invalid number.",
    "error": "Error",
    "need_admin": "Only an administrator can change the settings.",
    "working": "Please wait...",
    "test_sent": "Test message sent.",
    "test_failed": "Sending failed: {error}",
    "need_token": "Fill in the bot token.",
    "need_token_chat": "Fill in the token and the chat id.",
    "no_chats": "No conversation found. Send /start to the bot and try again.",
    "chat_found": "Chat found: {name} ({id})",
    "test_message": "UPSGuard test message",
    "tray_online": "Mains power (On Line)",
    "tray_on_battery": "Battery (power failure)",
    "tray_shutdown": "Shutting the PC down (power failure)",
    "tray_comm_lost": "No communication with the UPS",
    "tray_starting": "Starting...",
    "tray_no_service": "Service not installed",
    "tray_service_stopped": "Service stopped",
    "tray_no_data": "No data from the service",
    "tray_battery_line": "Battery: {text}",
    "tray_charging": "charging",
    "tray_load": "Load: {load}%",
    "tray_warnings": "Warnings: {warnings}",
    "menu_status": "Status",
    "menu_settings": "Settings...",
    "menu_log": "Open the log",
    "menu_folder": "Open the data folder",
    "menu_exit": "Exit the icon (the service keeps running)",
    "status_title": "UPSGuard - Status",
    "status_input": "Input",
    "status_output": "Output",
    "status_temp": "Temperature",
    "status_bank": "Battery bank",
    "status_updated": "Updated at {time}",
    "status_version": "UPSGuard {version}",
}


# -- event messages (Telegram, pop-ups, log) ------------------------------------------------

PT.update({
    "ev_started": "Monitoramento iniciado ({summary})",
    "ev_stopped": "Monitoramento parado",
    "ev_stopped_reason": "Monitoramento parado: {reason}",
    "reason_service_stopped": "serviço do UPSGuard parado",
    "reason_windows_shutdown": "o Windows está desligando",
    "reason_error": "erro interno, veja o upsguard.log (o Windows reinicia o serviço em 10 s)",
    "ev_comm_restored": "Comunicação com o nobreak restabelecida ({summary})",
    "ev_comm_lost": "Sem comunicação com o nobreak ({duration} sem resposta)",
    "ev_comm_lost_on_battery": "; último estado conhecido: em bateria, a contagem para desligar continua",
    "ev_power_fail": "Falta de energia - usando a bateria ({summary})",
    "ev_power_restored": "Energia restabelecida ({summary})",
    "ev_power_restored_after": "Energia restabelecida após {duration} em bateria ({summary})",
    "ev_shutdown_cancelled": "Desligamento do PC cancelado: a energia voltou",
    "ev_shutdown": "Desligando o PC - {reason} ({summary})",
    "reason_on_battery": "{duration} em bateria",
    "reason_battery_percent": "bateria em {percent}%",
    "reason_battery_low": "o nobreak avisou bateria baixa",
    "ev_alarm": "Alarme - {text}",
    "ev_alarm_cleared": "Normalizado - {text}",
    "alarm_fault": "Falha no nobreak: {fault}",
    "alarm_fault_unknown": "informada pelo nobreak",
    "alarm_overload": "Sobrecarga (carga {load}%)",
    "alarm_overtemp": "Temperatura alta ({temp} °C)",
    "alarm_bypass": "Nobreak em bypass: a carga não está protegida",
    "alarm_warning": "Aviso do nobreak: {text}",
    "ev_heartbeat": "Monitor ativo - {state}, modo {mode} ({summary})",
    "ev_heartbeat_alarms": "; alarmes ativos: {alarms}",
    "state_online": "energia OK",
    "state_on_battery": "EM BATERIA",
    "state_comm_lost": "SEM COMUNICAÇÃO",
    "state_shutdown": "desligando",
    "state_unknown": "ainda sem dados",
    "sum_load": "carga {load}%",
    "sum_input": "entrada {volts} V",
    "bat_state_charging": "carregando",
    "bat_state_charged": "carregada",
    "bat_state_discharging": "descarregando",
    "bat_state_unknown": "desconhecido",
    "bat_unknown": "bateria {state}",
    "bat_discharging": "bateria {percent}% ({volts} V/bateria)",
    "bat_online": "bateria {percent}%",
    "bat_charging": "bateria {percent}% (carregando)",
    "bat_runtime": ", ~{duration} de autonomia",
    "bat_volts": "{volts} V/bateria",
    "no_data": "sem dados",
    "dry_run": " [teste: nada foi executado]",
    "note_windows_in": "o Windows desliga em {seconds} s",
    "note_script_started": "script de desligamento iniciado",
    "note_script_refused": "script NÃO executado: {problem}",
    "note_script_failed": "não foi possível executar {script}",
    "script_exit_failed": "O script de desligamento FALHOU (código {code}): o que ele deveria desligar pode continuar ligado. Detalhes em C:\\ProgramData\\UPSGuard\\Data\\shutdown_script.log.",
    "script_timed_out": "O script de desligamento não terminou em {seconds} s e foi interrompido: o que ele deveria desligar pode continuar ligado. Detalhes em C:\\ProgramData\\UPSGuard\\Data\\shutdown_script.log.",
    "note_windows_refused": "o Windows recusou o comando de desligamento",
    "note_windows_aborted": "desligamento do Windows cancelado",
    "note_abort_failed": "não foi possível cancelar o desligamento do Windows (tarde demais?)",
    "note_nas_already": "o script de desligamento já tinha sido executado (ligue de novo o que ele desligou)",
    "windows_comment": "UPSGuard: falta de energia ({reason}). O Windows desliga em {seconds} s.",
    "popup_title": "UPSGuard",
    "test_cli": "Mensagem de teste do UPSGuard {version} ({when})",
})

EN.update({
    "ev_started": "Monitoring started ({summary})",
    "ev_stopped": "Monitoring stopped",
    "ev_stopped_reason": "Monitoring stopped: {reason}",
    "reason_service_stopped": "UPSGuard service stopped",
    "reason_windows_shutdown": "Windows is shutting down",
    "reason_error": "internal error, see upsguard.log (Windows restarts the service in 10 s)",
    "ev_comm_restored": "Communication with the UPS restored ({summary})",
    "ev_comm_lost": "Communication with the UPS lost ({duration} without reply)",
    "ev_comm_lost_on_battery": "; last known state: on battery, the shutdown timer keeps running",
    "ev_power_fail": "Power failure - running on battery ({summary})",
    "ev_power_restored": "Power restored ({summary})",
    "ev_power_restored_after": "Power restored after {duration} on battery ({summary})",
    "ev_shutdown_cancelled": "PC shutdown cancelled: power restored",
    "ev_shutdown": "Shutting the PC down - {reason} ({summary})",
    "reason_on_battery": "{duration} on battery",
    "reason_battery_percent": "battery at {percent}%",
    "reason_battery_low": "the UPS reports battery low",
    "ev_alarm": "Alarm - {text}",
    "ev_alarm_cleared": "Cleared - {text}",
    "alarm_fault": "UPS fault: {fault}",
    "alarm_fault_unknown": "reported by the UPS",
    "alarm_overload": "Overload (load {load}%)",
    "alarm_overtemp": "High temperature ({temp} °C)",
    "alarm_bypass": "UPS on bypass: the load is not protected",
    "alarm_warning": "UPS warning: {text}",
    "ev_heartbeat": "Monitor active - {state}, mode {mode} ({summary})",
    "ev_heartbeat_alarms": "; active alarms: {alarms}",
    "state_online": "power OK",
    "state_on_battery": "ON BATTERY",
    "state_comm_lost": "NO COMMUNICATION",
    "state_shutdown": "shutting down",
    "state_unknown": "no data yet",
    "sum_load": "load {load}%",
    "sum_input": "input {volts} V",
    "bat_state_charging": "charging",
    "bat_state_charged": "charged",
    "bat_state_discharging": "discharging",
    "bat_state_unknown": "unknown",
    "bat_unknown": "battery {state}",
    "bat_discharging": "battery {percent}% ({volts} V/battery)",
    "bat_online": "battery {percent}%",
    "bat_charging": "battery {percent}% (charging)",
    "bat_runtime": ", ~{duration} runtime",
    "bat_volts": "{volts} V/battery",
    "no_data": "no data",
    "dry_run": " [test: nothing was run]",
    "note_windows_in": "Windows shuts down in {seconds} s",
    "note_script_started": "shutdown script started",
    "note_script_refused": "script NOT run: {problem}",
    "note_script_failed": "could not run {script}",
    "script_exit_failed": "The shutdown script FAILED (code {code}): what it should shut down may still be on. Details in C:\\ProgramData\\UPSGuard\\Data\\shutdown_script.log.",
    "script_timed_out": "The shutdown script did not finish within {seconds} s and was stopped: what it should shut down may still be on. Details in C:\\ProgramData\\UPSGuard\\Data\\shutdown_script.log.",
    "note_windows_refused": "Windows refused the shutdown command",
    "note_windows_aborted": "Windows shutdown cancelled",
    "note_abort_failed": "could not cancel the Windows shutdown (too late?)",
    "note_nas_already": "the shutdown script had already run (turn back on what it shut down)",
    "windows_comment": "UPSGuard: power failure ({reason}). Windows shuts down in {seconds} s.",
    "popup_title": "UPSGuard",
    "test_cli": "UPSGuard {version} test message ({when})",
})

# -- desktop pop-ups: a short title and plain sentences (Telegram and the log keep the details)

PT.update({
    "pop_power_fail_title": "UPSGuard - Alerta de Energia",
    "pop_power_fail": "A energia da rede elétrica foi interrompida.\nO computador está operando pela bateria do nobreak.",
    "pop_runtime": "Autonomia restante estimada: {runtime}.",
    "pop_power_restored_title": "UPSGuard - Energia Restabelecida",
    "pop_power_restored": "A energia da rede elétrica voltou.\nO nobreak está recarregando a bateria.",
    "pop_power_restored_after": "A energia da rede elétrica voltou após {duration}.\nO nobreak está recarregando a bateria.",
    "pop_shutdown_title": "UPSGuard - Desligando o Computador",
    "pop_shutdown_on_battery": "A energia não voltou após {duration}.",
    "pop_shutdown_percent": "A bateria do nobreak chegou a {percent}%.",
    "pop_shutdown_low": "O nobreak avisou que a bateria está fraca.",
    "pop_shutdown_in": "O computador será desligado em {seconds} s.\nSalve o seu trabalho.",
    "pop_dry_run": "Modo de teste: o computador não será desligado.",
    "pop_cancelled_title": "UPSGuard - Desligamento Cancelado",
    "pop_script_failed_title": "UPSGuard - Falha no Script de Desligamento",
    "pop_cancelled": "A energia da rede elétrica voltou.\nO desligamento do computador foi cancelado.",
    "pop_comm_lost_title": "UPSGuard - Sem Comunicação",
    "pop_comm_lost": "O nobreak não responde há {duration}.\nVerifique o cabo USB.",
    "pop_comm_lost_on_battery": "Último estado conhecido: em bateria. A contagem para desligar continua.",
    "pop_alarm_title": "UPSGuard - Alarme do Nobreak",
    "dur_s": "{s} s",
    "dur_min": "{m} min",
    "dur_min_s": "{m} min {s} s",
    "dur_h": "{h} h {m:02d} min",
})

EN.update({
    "pop_power_fail_title": "UPSGuard - Power Alert",
    "pop_power_fail": "Mains power has been interrupted.\nThe computer is running on the UPS battery.",
    "pop_runtime": "Estimated runtime left: {runtime}.",
    "pop_power_restored_title": "UPSGuard - Power Restored",
    "pop_power_restored": "Mains power is back.\nThe UPS is recharging its battery.",
    "pop_power_restored_after": "Mains power came back after {duration}.\nThe UPS is recharging its battery.",
    "pop_shutdown_title": "UPSGuard - Shutting the Computer Down",
    "pop_shutdown_on_battery": "Power did not return after {duration}.",
    "pop_shutdown_percent": "The UPS battery is down to {percent}%.",
    "pop_shutdown_low": "The UPS reports that its battery is low.",
    "pop_shutdown_in": "The computer will shut down in {seconds} s.\nSave your work.",
    "pop_dry_run": "Test mode: the computer will not be shut down.",
    "pop_cancelled_title": "UPSGuard - Shutdown Cancelled",
    "pop_script_failed_title": "UPSGuard - Shutdown Script Failed",
    "pop_cancelled": "Mains power is back.\nThe computer shutdown has been cancelled.",
    "pop_comm_lost_title": "UPSGuard - No Communication",
    "pop_comm_lost": "The UPS has not answered for {duration}.\nCheck the USB cable.",
    "pop_comm_lost_on_battery": "Last known state: on battery. The shutdown countdown continues.",
    "pop_alarm_title": "UPSGuard - UPS Alarm",
    "dur_s": "{s} s",
    "dur_min": "{m} min",
    "dur_min_s": "{m} min {s} s",
    "dur_h": "{h} h {m:02d} min",
})

PT.update({
    "setup_title": "Instalação do UPSGuard",
    "setup_stopping": "Parando o UPSGuard, se estiver rodando...",
    "setup_copying": "Copiando o programa para {path}...",
    "setup_service": "Instalando e iniciando o serviço UPSGuard...",
    "setup_shortcuts": "Criando os atalhos e o ícone de status...",
    "setup_done": "UPSGuard {version} instalado.\nO serviço já está monitorando o nobreak.\n\n"
                  "Abrir as configurações agora (Telegram, programa a executar no desligamento)?",
    "setup_failed": "Não foi possível concluir:\n\n{error}\n\nVeja C:\\ProgramData\\UPSGuard\\Data\\upsguard.log.",
    "sc_settings": "UPSGuard - Configurações",
    "sc_tray": "UPSGuard - Ícone de status",
    "sc_data": "UPSGuard - Log e histórico",
    "sc_uninstall": "Desinstalar o UPSGuard",
    "sc_scripts": "UPSGuard - Scripts",
    "uninstall_confirm": "Desinstalar o UPSGuard?\n\nO PC deixa de ser desligado com segurança numa falta de energia.",
    "uninstall_remove_data": "Apagar também as configurações, o log, o histórico e os scripts do UPSGuard?\n\n"
                             "(C:\\ProgramData\\UPSGuard)\n\nEscolha Não para manter, por exemplo, para reinstalar depois.",
    "uninstall_done": "UPSGuard desinstalado.",
})

EN.update({
    "setup_title": "UPSGuard Setup",
    "setup_stopping": "Stopping UPSGuard, if it is running...",
    "setup_copying": "Copying the program to {path}...",
    "setup_service": "Installing and starting the UPSGuard service...",
    "setup_shortcuts": "Creating the shortcuts and the status icon...",
    "setup_done": "UPSGuard {version} is installed.\nThe service is already monitoring the UPS.\n\n"
                  "Open the settings now (Telegram, program to run on shutdown)?",
    "setup_failed": "Could not finish:\n\n{error}\n\nSee C:\\ProgramData\\UPSGuard\\Data\\upsguard.log.",
    "sc_settings": "UPSGuard - Settings",
    "sc_tray": "UPSGuard - Status icon",
    "sc_data": "UPSGuard - Log and history",
    "sc_uninstall": "Uninstall UPSGuard",
    "sc_scripts": "UPSGuard - Scripts",
    "uninstall_confirm": "Uninstall UPSGuard?\n\nThe PC will no longer be shut down safely on a power failure.",
    "uninstall_remove_data": "Also delete UPSGuard's settings, log, history and scripts?\n\n"
                             "(C:\\ProgramData\\UPSGuard)\n\nChoose No to keep them, for example to reinstall later.",
    "uninstall_done": "UPSGuard was uninstalled.",
})

REGISTRY_KEY = r"SOFTWARE\UPSGuard"  # HKLM; "Language" = "pt" or "en", written by the installer


def _installed_language() -> str | None:
    """The language chosen in the installer (readable by every account, the service's included)."""
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, REGISTRY_KEY) as key:
            value, _ = winreg.QueryValueEx(key, "Language")
    except (ImportError, OSError):
        return None
    value = str(value).lower()[:2]
    return value if value in ("pt", "en") else None


def language() -> str:
    """'pt' or 'en': UPSGUARD_LANG, else the installer's choice, else the Windows display language.
    (The service runs as SYSTEM, whose display language may differ from the user's: the
    installer's choice is what makes its messages follow the user.)"""
    forced = os.environ.get("UPSGUARD_LANG", "").lower()[:2]
    if forced in ("pt", "en"):
        return forced
    installed = _installed_language()
    if installed:
        return installed
    try:
        lang_id = ctypes.windll.kernel32.GetUserDefaultUILanguage()
    except (AttributeError, OSError):
        return "en"
    return "pt" if lang_id & 0x3FF == 0x16 else "en"  # LANG_PORTUGUESE


_TEXTS = PT if language() == "pt" else EN


def set_language(lang: str) -> None:
    """Switch the texts (tests)."""
    global _TEXTS
    _TEXTS = PT if lang == "pt" else EN


def current() -> str:
    return "pt" if _TEXTS is PT else "en"


def number(value: float, digits: int = 1) -> str:
    """12.5 -> '12,5' in Portuguese, '12.5' in English."""
    text = f"{value:.{digits}f}"
    return text.replace(".", ",") if current() == "pt" else text


def tr(key: str, **values: object) -> str:
    text = _TEXTS.get(key) or EN.get(key) or key
    return text.format(**values) if values else text
