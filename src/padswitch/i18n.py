"""Tiny translation table (English and Spanish).  Unknown keys are returned as-is,
so raw error text from the helper passes through untouched."""

from __future__ import annotations

import os

_STRINGS = {
    "en": {
        "app_title": "Controller switch",
        "on": "on",
        "off": "off",
        "state_on": "The system sees it",
        "state_off": "Hidden from the system",
        "state_unplugged": "Not connected",
        "no_pads": "No USB game controller found",
        "no_pads_hint": "Plug one in. A controller you switched off stays in the list.",
        "waiting_auth": "Waiting for permission…",
        "show_window": "Show window",
        "quit": "Quit",
        "controller_not_connected": "The controller is not plugged in.",
        "helper_missing": "padswitch-helper is not installed (run 'sudo padswitch install', or install the .deb/.rpm package).",
        "need_root": "Installing system-wide needs root: run it with sudo.",
        "not_a_bundle": "Only a source checkout or a portable bundle (AppImage) can install itself; use the .deb/.rpm package instead.",
        "installed": "Installed under {prefix}. Run 'padswitch' to start it.",
        "uninstalled": "Removed from {prefix}.",
        "pkexec_missing": "pkexec (polkit) is not installed.",
        "auth_cancelled": "Authentication cancelled.",
        "helper_failed": "The privileged helper failed.",
        "gtk_missing": "The GUI needs GTK 3 for Python (Debian/Ubuntu: sudo apt install python3-gi gir1.2-gtk-3.0).",
        "cli_no_pads": "No USB game controller found.",
        "cli_which": "Several controllers found; say which one (VID:PID, number or name):",
        "cli_unknown": "No controller matches '{sel}'.",
        "cli_ambiguous": "'{sel}' matches more than one controller:",
        "col_state": "STATE",
    },
    "es": {
        "app_title": "Interruptor de mando",
        "on": "activado",
        "off": "desactivado",
        "state_on": "El sistema lo reconoce",
        "state_off": "Oculto para el sistema",
        "state_unplugged": "No conectado",
        "no_pads": "No se encontró ningún mando USB",
        "no_pads_hint": "Conecta uno. Un mando que apagaste sigue apareciendo en la lista.",
        "waiting_auth": "Esperando permiso…",
        "show_window": "Mostrar ventana",
        "quit": "Salir",
        "controller_not_connected": "El mando no está conectado.",
        "helper_missing": "padswitch-helper no está instalado (ejecuta 'sudo padswitch install' o instala el paquete .deb/.rpm).",
        "need_root": "Instalar en el sistema requiere root: ejecútalo con sudo.",
        "not_a_bundle": "Solo un checkout del código o un paquete portátil (AppImage) puede instalarse a sí mismo; usa el paquete .deb/.rpm.",
        "installed": "Instalado en {prefix}. Ejecuta 'padswitch' para abrirlo.",
        "uninstalled": "Eliminado de {prefix}.",
        "pkexec_missing": "pkexec (polkit) no está instalado.",
        "auth_cancelled": "Autenticación cancelada.",
        "helper_failed": "Falló el ayudante con privilegios.",
        "gtk_missing": "La interfaz necesita GTK 3 para Python (Debian/Ubuntu: sudo apt install python3-gi gir1.2-gtk-3.0).",
        "cli_no_pads": "No se encontró ningún mando USB.",
        "cli_which": "Hay varios mandos; indica cuál (VID:PID, número o nombre):",
        "cli_unknown": "Ningún mando coincide con '{sel}'.",
        "cli_ambiguous": "'{sel}' coincide con más de un mando:",
        "col_state": "ESTADO",
    },
}


def language() -> str:
    for var in ("LC_ALL", "LC_MESSAGES", "LANG", "LANGUAGE"):
        value = os.environ.get(var, "")
        if value:
            code = value.lower()[:2]
            return code if code in _STRINGS else "en"
    return "en"


def t(key: str, **fmt) -> str:
    text = _STRINGS.get(language(), _STRINGS["en"]).get(key)
    if text is None:
        text = _STRINGS["en"].get(key, key)
    return text.format(**fmt) if fmt else text
