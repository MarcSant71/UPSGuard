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
    "script_warn": "Não será executado: {problem}. Coloque-o numa pasta protegida (ex.: C:\\ProgramData\\Scripts).",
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
    "battery_frame": "Baterias (para estimar a autonomia)",
    "capacity_ah": "Capacidade de cada bateria (Ah)",
    "rated_watts": "Potência do nobreak (W)",
    "save": "Salvar",
    "cancel": "Cancelar",
    "service_state": "Serviço: {state}",
    "state_running": "rodando",
    "state_stopped": "parado",
    "state_none": "não instalado",
    "saved": "Configurações salvas.",
    "saved_reloaded": "Configurações salvas e aplicadas ao serviço.",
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
    "unsaved": "Descartar as alterações?",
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
    "script_warn": "Will not run: {problem}. Put it in a protected folder (e.g. C:\\ProgramData\\Scripts).",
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
    "battery_frame": "Batteries (to estimate the runtime)",
    "capacity_ah": "Capacity of each battery (Ah)",
    "rated_watts": "UPS rated power (W)",
    "save": "Save",
    "cancel": "Cancel",
    "service_state": "Service: {state}",
    "state_running": "running",
    "state_stopped": "stopped",
    "state_none": "not installed",
    "saved": "Settings saved.",
    "saved_reloaded": "Settings saved and applied to the service.",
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
    "unsaved": "Discard the changes?",
}


def language() -> str:
    """'pt' or 'en'. UPSGUARD_LANG overrides the Windows display language."""
    forced = os.environ.get("UPSGUARD_LANG", "").lower()[:2]
    if forced in ("pt", "en"):
        return forced
    try:
        lang_id = ctypes.windll.kernel32.GetUserDefaultUILanguage()
    except (AttributeError, OSError):
        return "en"
    return "pt" if lang_id & 0x3FF == 0x16 else "en"  # LANG_PORTUGUESE


_TEXTS = PT if language() == "pt" else EN


def tr(key: str, **values: object) -> str:
    text = _TEXTS.get(key) or EN.get(key) or key
    return text.format(**values) if values else text
