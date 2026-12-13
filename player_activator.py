import hashlib
import json
import locale
import os
import platform
import shutil
import tempfile
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from urllib import error, request
import zipfile

SERVER_URL = os.environ.get("MODSAFE_SERVER_URL", "https://modsafe.onrender.com").rstrip("/")
REQUEST_TIMEOUT = 45

SUPPORTED_LANGUAGES = {
    "en": "English",
    "hu": "Magyar",
    "de": "Deutsch",
    "es": "Español",
    "fr": "Français",
}

TRANSLATIONS = {
    "en": {
        "window_title": "ModSafe - Automatic Activator",
        "language_label": "Language:",
        "zip_label": "1. Protected mod downloaded from Patreon (.zip):",
        "browse_btn": "Browse...",
        "mods_dir_label": "2. Game Mods folder (installation target):",
        "folder_btn": "Folder...",
        "email_label": "3. Your Patreon email (automatic membership check):",
        "activate_btn": "Check Membership & Install",
        "checking_btn": "Checking membership...",
        "dialog_zip_title": "Select protected mod archive (.zip)",
        "dialog_zip_filter": "ZIP archives (*.zip)",
        "dialog_dir_title": "Select game Mods folder",
        "err_title": "Access Denied",
        "warn_title": "Missing Information",
        "info_title": "Installation Complete",
        "warn_missing_fields": "Please select the protected .zip file, the target Mods folder, and enter your Patreon email.",
        "warn_invalid_zip": "This is not a valid ModSafe protected package (missing modsafe_manifest.json).",
        "err_unknown_mod": "Unknown mod identifier.",
        "err_no_active_sub": "You do not have an active Patreon membership for this mod (or the membership expired/was cancelled).",
        "err_hwid_limit": "Device limit reached for this membership.",
        "err_network": "Could not reach the ModSafe server ({reason}). Please try again.",
        "err_server": "Server returned an error ({status}): {detail}",
        "success_msg": "Mod successfully activated and installed to:\n{target}",
    },
    "hu": {
        "window_title": "ModSafe - Automatikus Aktiváló",
        "language_label": "Nyelv:",
        "zip_label": "1. Patreonról letöltött védett mod (.zip):",
        "browse_btn": "Tallózás...",
        "mods_dir_label": "2. Játék Mods mappa (ahová települjön):",
        "folder_btn": "Mappa...",
        "email_label": "3. Patreon e-mail címed (automatikus tagság-ellenőrzés):",
        "activate_btn": "Automatikus jogosultság-ellenőrzés...",
        "checking_btn": "Jogosultság ellenőrzése...",
        "dialog_zip_title": "Válaszd ki a védett mod csomagot (.zip)",
        "dialog_zip_filter": "ZIP archívumok (*.zip)",
        "dialog_dir_title": "Válaszd ki a játék Mods mappáját",
        "err_title": "Hozzáférés megtagadva",
        "warn_title": "Hiányzó adat",
        "info_title": "Telepítés kész",
        "warn_missing_fields": "Add meg a védett .zip fájlt, a cél Mods mappát és a Patreon e-mail címedet.",
        "warn_invalid_zip": "Ez nem érvényes ModSafe védett csomag (hiányzik a modsafe_manifest.json).",
        "err_unknown_mod": "Ismeretlen mod azonosító.",
        "err_no_active_sub": "Nincs aktív Patreon tagságod ehhez a modhoz (vagy a tagság lejárt/lemondásra került).",
        "err_hwid_limit": "Elérted a tagsághoz tartozó eszközlimitet.",
        "err_network": "Nem sikerült elérni a ModSafe szervert ({reason}). Próbáld újra.",
        "err_server": "A szerver hibát adott vissza ({status}): {detail}",
        "success_msg": "A mod sikeresen aktiválva és telepítve ide:\n{target}",
    },
    "de": {
        "window_title": "ModSafe - Automatischer Aktivator",
        "language_label": "Sprache:",
        "zip_label": "1. Von Patreon heruntergeladener geschützter Mod (.zip):",
        "browse_btn": "Durchsuchen...",
        "mods_dir_label": "2. Spiele-Mods-Ordner (Zielverzeichnis):",
        "folder_btn": "Ordner...",
        "email_label": "3. Deine Patreon-E-Mail (automatische Mitgliedsprüfung):",
        "activate_btn": "Mitgliedschaft prüfen & Installieren",
        "checking_btn": "Mitgliedschaft wird geprüft...",
        "dialog_zip_title": "Geschütztes Mod-Archiv (.zip) auswählen",
        "dialog_zip_filter": "ZIP-Archive (*.zip)",
        "dialog_dir_title": "Spiele-Mods-Ordner auswählen",
        "err_title": "Zugriff verweigert",
        "warn_title": "Fehlende Angaben",
        "info_title": "Installation abgeschlossen",
        "warn_missing_fields": "Bitte wähle die geschützte .zip-Datei, den Mods-Ordner und deine Patreon-E-Mail aus.",
        "warn_invalid_zip": "Dies ist kein gültiges ModSafe-Paket (modsafe_manifest.json fehlt).",
        "err_unknown_mod": "Unbekannte Mod-ID.",
        "err_no_active_sub": "Du hast keine aktive Patreon-Mitgliedschaft für diesen Mod (oder sie ist abgelaufen/gekündigt).",
        "err_hwid_limit": "Gerätelimit für diese Mitgliedschaft erreicht.",
        "err_network": "ModSafe-Server nicht erreichbar ({reason}). Bitte erneut versuchen.",
        "err_server": "Serverfehler ({status}): {detail}",
        "success_msg": "Mod erfolgreich aktiviert und installiert nach:\n{target}",
    },
    "es": {
        "window_title": "ModSafe - Activador Automático",
        "language_label": "Idioma:",
        "zip_label": "1. Mod protegido descargado de Patreon (.zip):",
        "browse_btn": "Examinar...",
        "mods_dir_label": "2. Carpeta Mods del juego (destino de instalación):",
        "folder_btn": "Carpeta...",
        "email_label": "3. Tu correo de Patreon (verificación automática):",
        "activate_btn": "Verificar membresía e instalar",
        "checking_btn": "Verificando membresía...",
        "dialog_zip_title": "Selecciona el archivo de mod protegido (.zip)",
        "dialog_zip_filter": "Archivos ZIP (*.zip)",
        "dialog_dir_title": "Selecciona la carpeta Mods del juego",
        "err_title": "Acceso denegado",
        "warn_title": "Faltan datos",
        "info_title": "Instalación completada",
        "warn_missing_fields": "Selecciona el archivo .zip protegido, la carpeta Mods y tu correo de Patreon.",
        "warn_invalid_zip": "No es un paquete protegido de ModSafe válido (falta modsafe_manifest.json).",
        "err_unknown_mod": "Identificador de mod desconocido.",
        "err_no_active_sub": "No tienes una membresía activa de Patreon para este mod (o ha caducado/fue cancelada).",
        "err_hwid_limit": "Se alcanzó el límite de dispositivos para esta membresía.",
        "err_network": "No se pudo conectar con el servidor de ModSafe ({reason}). Inténtalo de nuevo.",
        "err_server": "Error del servidor ({status}): {detail}",
        "success_msg": "Mod activado e instalado correctamente en:\n{target}",
    },
    "fr": {
        "window_title": "ModSafe - Activateur Automatique",
        "language_label": "Langue :",
        "zip_label": "1. Mod protégé téléchargé depuis Patreon (.zip) :",
        "browse_btn": "Parcourir...",
        "mods_dir_label": "2. Dossier Mods du jeu (destination) :",
        "folder_btn": "Dossier...",
        "email_label": "3. Votre e-mail Patreon (vérification automatique) :",
        "activate_btn": "Vérifier l'abonnement et installer",
        "checking_btn": "Vérification en cours...",
        "dialog_zip_title": "Sélectionner l'archive du mod protégé (.zip)",
        "dialog_zip_filter": "Archives ZIP (*.zip)",
        "dialog_dir_title": "Sélectionner le dossier Mods du jeu",
        "err_title": "Accès refusé",
        "warn_title": "Informations manquantes",
        "info_title": "Installation terminée",
        "warn_missing_fields": "Veuillez choisir le fichier .zip protégé, le dossier Mods et votre e-mail Patreon.",
        "warn_invalid_zip": "Ce n'est pas un paquet protégé ModSafe valide (modsafe_manifest.json manquant).",
        "err_unknown_mod": "Identifiant de mod inconnu.",
        "err_no_active_sub": "Vous n'avez pas d'abonnement Patreon actif pour ce mod (ou il a expiré/été annulé).",
        "err_hwid_limit": "Limite d'appareils atteinte pour cet abonnement.",
        "err_network": "Impossible de joindre le serveur ModSafe ({reason}). Réessayez.",
        "err_server": "Erreur serveur ({status}) : {detail}",
        "success_msg": "Mod activé et installé avec succès dans :\n{target}",
    },
}


def _config_path() -> Path:
    base = Path(os.environ.get("APPDATA", Path.home()))
    return base / "ModSafe" / "activator_settings.json"


def detect_system_language() -> str:
    try:
        loc = (locale.getlocale()[0] or "").lower()
    except Exception:
        loc = ""
    for code in SUPPORTED_LANGUAGES:
        if loc.startswith(code):
            return code
    return "en"


def load_saved_language() -> str:
    cfg = _config_path()
    if cfg.exists():
        try:
            data = json.loads(cfg.read_text(encoding="utf-8"))
            lang = data.get("lang")
            if lang in SUPPORTED_LANGUAGES:
                return lang
        except Exception:
            pass
    return detect_system_language()


def save_language(lang: str) -> None:
    if lang not in SUPPORTED_LANGUAGES:
        return
    cfg = _config_path()
    cfg.parent.mkdir(parents=True, exist_ok=True)
    cfg.write_text(json.dumps({"lang": lang}, indent=2), encoding="utf-8")


def get_hwid() -> str:
    raw = f"{platform.node()}|{platform.system()}|{platform.machine()}|{os.environ.get('COMPUTERNAME', '')}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:32]


def read_manifest_from_zip(zip_path: Path) -> dict | None:
    try:
        with zipfile.ZipFile(zip_path, "r") as zf:
            if "modsafe_manifest.json" not in zf.namelist():
                return None
            return json.loads(zf.read("modsafe_manifest.json").decode("utf-8"))
    except Exception:
        return None


def extract_mod_payload(zip_path: Path, target_dir: Path) -> Path:
    target_dir.mkdir(parents=True, exist_ok=True)
    dest_folder = target_dir / zip_path.stem.replace("_MODSAFE_PROTECTED", "")
    dest_folder.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        with zipfile.ZipFile(zip_path, "r") as zf:
            zf.extractall(tmp_path)
        for item in tmp_path.iterdir():
            if item.name == "modsafe_manifest.json":
                continue
            target_item = dest_folder / item.name
            if item.is_dir():
                if target_item.exists():
                    shutil.rmtree(target_item)
                shutil.copytree(item, target_item)
            else:
                shutil.copy2(item, target_item)
    return dest_folder


class ModSafeActivatorApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.lang = load_saved_language()
        self.is_busy = False

        self.root.geometry("620x320")
        self.root.resizable(False, False)

        self.zip_var = tk.StringVar()
        self.dir_var = tk.StringVar()
        self.email_var = tk.StringVar()

        self._build_ui()
        self._apply_language(self.lang)

    def t(self, key: str, **kwargs) -> str:
        text = TRANSLATIONS.get(self.lang, TRANSLATIONS["en"]).get(
            key, TRANSLATIONS["en"].get(key, key)
        )
        return text.format(**kwargs) if kwargs else text

    def _build_ui(self) -> None:
        pad = {"padx": 16, "pady": 4}

        top_bar = tk.Frame(self.root)
        top_bar.pack(fill="x", padx=16, pady=(10, 2))
        self.lbl_lang = tk.Label(top_bar)
        self.lbl_lang.pack(side="right", padx=(0, 6))

        display_values = [f"{code.upper()} - {name}" for code, name in SUPPORTED_LANGUAGES.items()]
        self.lang_combo = ttk.Combobox(top_bar, values=display_values, state="readonly", width=16)
        self.lang_combo.pack(side="right")
        self.lang_combo.bind("<<ComboboxSelected>>", self._on_lang_changed)

        self.lbl_zip = tk.Label(self.root, anchor="w")
        self.lbl_zip.pack(fill="x", **pad)
        zip_row = tk.Frame(self.root)
        zip_row.pack(fill="x", padx=16)
        tk.Entry(zip_row, textvariable=self.zip_var).pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.btn_zip = tk.Button(zip_row, width=12, command=self._pick_zip)
        self.btn_zip.pack(side="right")

        self.lbl_dir = tk.Label(self.root, anchor="w")
        self.lbl_dir.pack(fill="x", **pad)
        dir_row = tk.Frame(self.root)
        dir_row.pack(fill="x", padx=16)
        tk.Entry(dir_row, textvariable=self.dir_var).pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.btn_dir = tk.Button(dir_row, width=12, command=self._pick_dir)
        self.btn_dir.pack(side="right")

        self.lbl_email = tk.Label(self.root, anchor="w")
        self.lbl_email.pack(fill="x", **pad)
        tk.Entry(self.root, textvariable=self.email_var).pack(fill="x", padx=16)

        self.btn_activate = tk.Button(
            self.root,
            bg="#0078D7",
            fg="white",
            font=("Segoe UI", 10, "bold"),
            height=2,
            command=self._on_activate,
        )
        self.btn_activate.pack(fill="x", padx=16, pady=(16, 12))

    def _apply_language(self, lang: str) -> None:
        self.lang = lang if lang in SUPPORTED_LANGUAGES else "en"
        save_language(self.lang)
        self.root.title(self.t("window_title"))
        self.lbl_lang.config(text=self.t("language_label"))
        self.lang_combo.set(f"{self.lang.upper()} - {SUPPORTED_LANGUAGES[self.lang]}")
        self.lbl_zip.config(text=self.t("zip_label"))
        self.btn_zip.config(text=self.t("browse_btn"))
        self.lbl_dir.config(text=self.t("mods_dir_label"))
        self.btn_dir.config(text=self.t("folder_btn"))
        self.lbl_email.config(text=self.t("email_label"))
        self.btn_activate.config(
            text=self.t("checking_btn") if self.is_busy else self.t("activate_btn")
        )

    def _on_lang_changed(self, _event=None) -> None:
        selected = self.lang_combo.get().split(" - ")[0].strip().lower()
        if selected in SUPPORTED_LANGUAGES:
            self._apply_language(selected)

    def _pick_zip(self) -> None:
        path = filedialog.askopenfilename(
            title=self.t("dialog_zip_title"),
            filetypes=[(self.t("dialog_zip_filter"), "*.zip")],
        )
        if path:
            self.zip_var.set(path)

    def _pick_dir(self) -> None:
        path = filedialog.askdirectory(title=self.t("dialog_dir_title"))
        if path:
            self.dir_var.set(path)

    def _on_activate(self) -> None:
        if self.is_busy:
            return
        zip_str = self.zip_var.get().strip()
        dir_str = self.dir_var.get().strip()
        email_str = self.email_var.get().strip().lower()

        if not zip_str or not dir_str or not email_str:
            messagebox.showwarning(self.t("warn_title"), self.t("warn_missing_fields"))
            return

        zip_path = Path(zip_str)
        manifest = read_manifest_from_zip(zip_path)
        if not manifest or not manifest.get("mod_id"):
            messagebox.showwarning(self.t("warn_title"), self.t("warn_invalid_zip"))
            return

        self.is_busy = True
        self.btn_activate.config(state="disabled", text=self.t("checking_btn"))
        self.root.update()

        try:
            payload = {
                "patron_identifier": email_str,
                "mod_id": manifest.get("mod_id"),
                "required_tier_id": manifest.get("required_tier_id"),
                "hwid": get_hwid(),
                "lang": self.lang,
            }
            req = request.Request(
                f"{SERVER_URL}/api/verify",
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with request.urlopen(req, timeout=REQUEST_TIMEOUT) as resp:
                resp_data = json.loads(resp.read().decode("utf-8"))

            if not resp_data.get("allowed"):
                reason = resp_data.get("reason", "no_active_sub")
                msg_map = {
                    "unknown_mod": self.t("err_unknown_mod"),
                    "no_active_sub": self.t("err_no_active_sub"),
                    "hwid_limit": self.t("err_hwid_limit"),
                }
                messagebox.showerror(
                    self.t("err_title"),
                    resp_data.get("message") or msg_map.get(reason, self.t("err_no_active_sub")),
                )
                return

            installed_path = extract_mod_payload(zip_path, Path(dir_str))
            messagebox.showinfo(self.t("info_title"), self.t("success_msg", target=installed_path))

        except error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="ignore")
            messagebox.showerror(
                self.t("err_title"),
                self.t("err_server", status=exc.code, detail=detail[:200]),
            )
        except error.URLError as exc:
            messagebox.showerror(
                self.t("err_title"),
                self.t("err_network", reason=exc.reason),
            )
        except Exception as exc:
            messagebox.showerror(
                self.t("err_title"),
                self.t("err_network", reason=str(exc)),
            )
        finally:
            self.is_busy = False
            self.btn_activate.config(state="normal", text=self.t("activate_btn"))


if __name__ == "__main__":
    root = tk.Tk()
    app = ModSafeActivatorApp(root)
    root.mainloop()
