"""User-facing strings, in English, French and Spanish respectively."""
import os
import subprocess

VERSION = "2.0"
BUILD = 1

MESSAGES = {
    "client": ("Add a Desktop client_secrets.json to 0 - ADMIN.",
               "Place le fichier client_secrets.json pour ordinateur dans 0 - ADMIN.",
               "Guarda client_secrets.json de escritorio en 0 - ADMIN."),
    "auth": ("Reconnect Google with --connect.", "Reconnecte Google avec --connect.",
             "Vuelve a conectar Google con --connect."),
    "denied": ("Authorization cancelled or expired. No changes.",
               "Autorisation annulée ou expirée. Aucun changement.",
               "Autorización cancelada o caducada. Sin cambios."),
    "scope": ("YouTube upload permission missing.", "Autorisation d’envoi sur YouTube manquante.",
              "Falta el permiso para subir vídeos a YouTube."),
    "check": ("Google renewed YouTube upload access. No video sent.",
              "Google a renouvelé l’accès à l’envoi sur YouTube. Aucune vidéo envoyée.",
              "Google renovó el acceso para subir vídeos a YouTube. No se envió ningún vídeo."),
    "connect": ("Choose your YouTube channel in the browser. To open it manually on this Mac, use",
                "Choisis ta chaîne YouTube dans le navigateur. Pour ouvrir la page sur ce Mac, utilise",
                "Elige tu canal de YouTube en el navegador. Para abrir la página en este Mac, usa"),
    "saved": ("Google connected. You can close this tab.",
              "Google est connecté. Tu peux fermer cet onglet.",
              "Google está conectado. Puedes cerrar esta pestaña."),
    "network": ("Cannot reach Google. Check your connection.",
                "Google est inaccessible. Vérifie ta connexion.",
                "No se puede contactar con Google. Comprueba tu conexión."),
    "error": ("Check the installation and folder permissions.",
              "Vérifie l’installation et les autorisations des dossiers.",
              "Comprueba la instalación y los permisos de las carpetas."),
    "usage": ("Use --connect, --check, --probe, --version, --history or a video in 1 - INBOX.",
              "Utilise --connect, --check, --probe, --version, --history ou une vidéo de 1 - INBOX.",
              "Usa --connect, --check, --probe, --version, --history o un vídeo de 1 - INBOX."),
    "timeout": ("Export still changing or empty. Check 1 - INBOX.",
                "Export en cours ou vide. Vérifie 1 - INBOX.",
                "Exportación en curso o vacía. Revisa 1 - INBOX."),
    "changed": ("File moved or changed. Check the export before retrying.",
                "Fichier déplacé ou modifié. Vérifie l’export avant de réessayer.",
                "Archivo movido o modificado. Comprueba la exportación antes de reintentar."),
    "review": ("Upload unconfirmed. Check YouTube Studio before retrying.",
               "Envoi non confirmé. Vérifie YouTube Studio avant de réessayer.",
               "Subida sin confirmar. Revisa YouTube Studio antes de reintentar."),
    "done": ("Private upload accepted.", "Envoi privé accepté.", "Subida privada aceptada."),
    "duplicate": ("Already uploaded. Archived without sending again.",
                  "Déjà envoyée. Vidéo archivée sans nouvel envoi.",
                  "Ya se había subido. Vídeo archivado sin volver a enviarlo."),
    "rejected": ("YouTube rejected the upload.", "YouTube a refusé l’envoi.",
                 "YouTube rechazó la subida."),
    "archive": ("Could not archive. Check 1 - INBOX and the log.",
                "Classement impossible. Vérifie 1 - INBOX et le journal.",
                "No se pudo archivar. Revisa 1 - INBOX y el registro."),
    "installed": ("Installed. Run --connect once, then --check.",
                  "Installation terminée. Lance --connect une fois, puis --check.",
                  "Instalación terminada. Ejecuta --connect una vez y luego --check."),
    "python": ("Python 3.10+ and the Google API client are required. Run install.command.",
               "Python 3.10+ et le client Google sont requis. Lance install.command.",
               "Se necesitan Python 3.10+ y el cliente de Google. Ejecuta install.command."),
    "probe_ok": ("Folder Action received the test file. No video sent.",
                 "L’action de dossier a reçu le fichier de test. Aucune vidéo envoyée.",
                 "La acción de carpeta recibió el archivo de prueba. No se envió ningún vídeo."),
    "probe_error": ("No response. Check the Automator Folder Action and Downloads permissions.",
                    "Aucune réponse. Vérifie l’action Automator et les droits sur Téléchargements.",
                    "Sin respuesta. Comprueba la acción de Automator y el acceso a Descargas."),
    "waiting": ("Waiting for export.", "Attente de la fin de l’export.", "Esperando la exportación."),
    "sending": ("Uploading privately.", "Envoi en privé.", "Subida privada en curso."),
}


def language():
    lang = os.environ.get("YTAU_LANG")
    if not lang:
        try:
            lang = subprocess.check_output(
                ["/usr/bin/defaults", "read", "-g", "AppleLanguages"],
                text=True, timeout=3, stderr=subprocess.DEVNULL
            ).lstrip(' (\n\t"')
        except (OSError, subprocess.SubprocessError):
            lang = os.environ.get("LANG", "")
    return {"fr": 1, "es": 2}.get(lang[:2].lower(), 0)


LANGUAGE = language()


def tr(key):
    return MESSAGES[key][LANGUAGE]


class Problem(Exception):
    """Only these keys and a small set of non-sensitive codes go to user logs."""

    def __init__(self, key, code=""):
        self.key = key
        self.code = code
        super().__init__(tr(key) + (f" ({code})" if code else ""))
