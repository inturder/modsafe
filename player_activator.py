import hashlib
import json
import os
import platform
import tkinter as tk
import uuid
import zipfile
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

import requests

SERVER_URL = os.environ.get("MODSAFE_SERVER_URL", "https://modsafe.onrender.com").rstrip("/")

BG_MAIN = "#0f1117"
BG_CARD = "#171b24"
BG_INPUT = "#0c0f14"
BORDER = "#2a3140"
FG_TEXT = "#f3f4f6"
FG_MUTED = "#9ca3af"
ACCENT = "#2563eb"
ACCENT_HOVER = "#1d4ed8"

I18N = {
    "en": {
        "title": "ModSafe Activator",
        "subtitle": "Protected Mod Verification & Installer",
        "lang": "Language:",
        "email": "Patreon Email:",
        "email_hint": "Enter the email linked to your Patreon membership",
        "zip_file": "Protected Mod ZIP:",
        "target_dir": "Target Mods Folder:",
        "browse": "Browse...",
        "activate": "Activate & Install Mod",
        "status_ready": "Ready.",
        "status_checking": "Verifying membership & hardware ID...",
        "status_extracting": "Extracting protected mod files...",
        "err_missing_fields": "Please fill in your Patreon email, select the protected ZIP, and choose a target folder.",
        "err_invalid_zip": "Selected file is not a valid ZIP archive.",
        "err_missing_manifest": "modsafe_manifest.json or mod_id is missing inside the ZIP.",
        "err_network": "Could not reach the server:",
        "err_unknown_mod": "Unknown mod identifier.",
        "err_no_sub": "No active subscription or required tier mismatch.",
        "err_hwid": "Hardware device limit reached for this mod.",
        "err_denied": "Access denied by server:",
        "success_title": "Mod Activated",
        "success_msg": "Mod successfully activated and extracted to:\n{dest}",
    },
    "hu": {
        "title": "ModSafe Aktiváló",
        "subtitle": "Védett modok ellenőrzése és telepítése",
        "lang": "Nyelv:",
        "email": "Patreon e-mail cím:",
        "email_hint": "Add meg a Patreon-tagságodhoz tartozó e-mail címet",
        "zip_file": "Védett Mod ZIP:",
        "target_dir": "Cél Mods mappa:",
        "browse": "Tallózás...",
        "activate": "Mod aktiválása és telepítése",
        "status_ready": "Kész.",
        "status_checking": "Tagság és eszközazonosító (HWID) ellenőrzése...",
        "status_extracting": "Védett modfájlok kicsomagolása...",
        "err_missing_fields": "Töltsd ki a Patreon e-mail címet, válaszd ki a védett ZIP fájlt és a célmappát.",
        "err_invalid_zip": "A kiválasztott fájl nem érvényes ZIP archívum.",
        "err_missing_manifest": "Hiányzik a modsafe_manifest.json vagy a mod_id a ZIP fájlból.",
        "err_network": "A szerver nem érhető el:",
        "err_unknown_mod": "Ismeretlen mod azonosító.",
        "err_no_sub": "Nincs aktív tagság, vagy nem megfelelő a tier.",
        "err_hwid": "Elérted a maximális eszközlimitet (HWID) ennél a modnál.",
        "err_denied": "A szerver megtagadta a hozzáférést:",
        "success_title": "Mod aktiválva",
        "success_msg": "A mod sikeresen aktiválva és kicsomagolva ide:\n{dest}",
    },
    "de": {
        "title": "ModSafe Aktivator",
        "subtitle": "Geschützte Mod-Prüfung & Installation",
        "lang": "Sprache:",
        "email": "Patreon-E-Mail:",
        "email_hint": "Gib die E-Mail-Adresse deiner Patreon-Mitgliedschaft ein",
        "zip_file": "Geschütztes Mod-ZIP:",
        "target_dir": "Ziel-Mod-Ordner:",
        "browse": "Durchsuchen...",
        "activate": "Mod aktivieren & installieren",
        "status_ready": "Bereit.",
        "status_checking": "Mitgliedschaft und Hardware-ID (HWID) werden geprüft...",
        "status_extracting": "Geschützte Mod-Dateien werden entpackt...",
        "err_missing_fields": "Bitte Patreon-E-Mail, geschütztes ZIP und Zielordner angeben.",
        "err_invalid_zip": "Die ausgewählte Datei ist kein gültiges ZIP-Archiv.",
        "err_missing_manifest": "modsafe_manifest.json oder mod_id fehlt im ZIP-Archiv.",
        "err_network": "Server nicht erreichbar:",
        "err_unknown_mod": "Unbekannte Mod-Kennung.",
        "err_no_sub": "Kein aktives Abonnement oder passendes Tier.",
        "err_hwid": "Gerätelimit (HWID) für diesen Mod erreicht.",
        "err_denied": "Zugriff vom Server verweigert:",
        "success_title": "Mod aktiviert",
        "success_msg": "Mod erfolgreich aktiviert und entpackt nach:\n{dest}",
    },
    "es": {
        "title": "Activador ModSafe",
        "subtitle": "Verificación e instalación de mods protegidos",
        "lang": "Idioma:",
        "email": "Correo de Patreon:",
        "email_hint": "Introduce el correo vinculado a tu suscripción de Patreon",
        "zip_file": "ZIP de mod protegido:",
        "target_dir": "Carpeta destino de mods:",
        "browse": "Examinar...",
        "activate": "Activar e instalar mod",
        "status_ready": "Listo.",
        "status_checking": "Verificando suscripción e identificador de hardware (HWID)...",
        "status_extracting": "Extrayendo archivos protegidos del mod...",
        "err_missing_fields": "Completa tu correo de Patreon, el archivo ZIP protegido y la carpeta destino.",
        "err_invalid_zip": "El archivo seleccionado no es un ZIP válido.",
        "err_missing_manifest": "Falta modsafe_manifest.json o mod_id dentro del ZIP.",
        "err_network": "No se pudo conectar con el servidor:",
        "err_unknown_mod": "Identificador de mod desconocido.",
        "err_no_sub": "Sin suscripción activa o el tier no coincide.",
        "err_hwid": "Límite de dispositivos (HWID) alcanzado para este mod.",
        "err_denied": "Acceso denegado por el servidor:",
        "success_title": "Mod activado",
        "success_msg": "Mod activado y extraído correctamente en:\n{dest}",
    },
    "fr": {
        "title": "Activateur ModSafe",
        "subtitle": "Vérification et installation de mods protégés",
        "lang": "Langue :",
        "email": "E-mail Patreon :",
        "email_hint": "Saisissez l'e-mail lié à votre abonnement Patreon",
        "zip_file": "ZIP du mod protégé :",
        "target_dir": "Dossier cible des mods :",
        "browse": "Parcourir...",
        "activate": "Activer et installer le mod",
        "status_ready": "Prêt.",
        "status_checking": "Vérification de l'abonnement et de l'identifiant matériel (HWID)...",
        "status_extracting": "Extraction des fichiers protégés du mod...",
        "err_missing_fields": "Renseignez votre e-mail Patreon, le ZIP protégé et le dossier cible.",
        "err_invalid_zip": "Le fichier sélectionné n'est pas une archive ZIP valide.",
        "err_missing_manifest": "modsafe_manifest.json ou mod_id manquant dans le ZIP.",
        "err_network": "Impossible de joindre le serveur :",
        "err_unknown_mod": "Identifiant de mod inconnu.",
        "err_no_sub": "Aucun abonnement actif ou palier requis non valide.",
        "err_hwid": "Limite d'appareils (HWID) atteinte pour ce mod.",
        "err_denied": "Accès refusé par le serveur :",
        "success_title": "Mod activé",
        "success_msg": "Mod activé et extrait avec succès vers :\n{dest}",
    },
}


def get_hwid() -> str:
    raw = f"{platform.node()}|{platform.system()}|{platform.machine()}|{uuid.getnode()}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def read_manifest(zip_path: Path) -> dict | None:
    if not zipfile.is_zipfile(zip_path):
        return None
    with zipfile.ZipFile(zip_path, "r") as zf:
        if "modsafe_manifest.json" not in zf.namelist():
            return None
        try:
            data = json.loads(zf.read("modsafe_manifest.json").decode("utf-8"))
            return data if isinstance(data, dict) else None
        except Exception:
            return None


def extract_mod(zip_path: Path, target_dir: Path) -> None:
    target_dir.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path, "r") as zf:
        for member in zf.infolist():
            if member.filename == "modsafe_manifest.json":
                continue
            zf.extract(member, path=target_dir)


class ActivatorApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.lang = "en"
        self.hwid = get_hwid()

        self.root.configure(bg=BG_MAIN)
        self.root.geometry("620x420")
        self.root.minsize(580, 400)

        self._configure_styles()

        container = tk.Frame(root, bg=BG_MAIN, padx=18, pady=16)
        container.pack(fill="both", expand=True)

        # Fejléc sáv
        header = tk.Frame(container, bg=BG_MAIN)
        header.pack(fill="x", pady=(0, 12))

        title_col = tk.Frame(header, bg=BG_MAIN)
        title_col.pack(side="left", fill="x", expand=True)

        self.lbl_app_name = tk.Label(
            title_col,
            text="MODSAFE",
            bg=BG_MAIN,
            fg="#60a5fa",
            font=("Segoe UI", 10, "bold"),
            anchor="w",
        )
        self.lbl_app_name.pack(fill="x")

        self.lbl_subtitle = tk.Label(
            title_col,
            text="",
            bg=BG_MAIN,
            fg=FG_MUTED,
            font=("Segoe UI", 9),
            anchor="w",
        )
        self.lbl_subtitle.pack(fill="x")

        lang_box = tk.Frame(header, bg=BG_CARD, padx=10, pady=6, highlightbackground=BORDER, highlightthickness=1)
        lang_box.pack(side="right")

        self.lbl_lang = tk.Label(lang_box, text="", bg=BG_CARD, fg=FG_TEXT, font=("Segoe UI", 9, "bold"))
        self.lbl_lang.pack(side="left", padx=(0, 6))

        self.lang_var = tk.StringVar(value=self.lang)
        self.lang_combo = ttk.Combobox(
            lang_box,
            textvariable=self.lang_var,
            values=["en", "hu", "de", "es", "fr"],
            width=5,
            state="readonly",
            style="Dark.TCombobox",
        )
        self.lang_combo.pack(side="left")
        self.lang_combo.bind("<<ComboboxSelected>>", self._on_lang_change)

        # Űrlapkártya
        card = tk.Frame(container, bg=BG_CARD, padx=16, pady=14, highlightbackground=BORDER, highlightthickness=1)
        card.pack(fill="both", expand=True)
        card.columnconfigure(1, weight=1)

        # E-mail sor
        self.lbl_email = tk.Label(card, text="", bg=BG_CARD, fg=FG_TEXT, font=("Segoe UI", 9, "bold"), anchor="w")
        self.lbl_email.grid(row=0, column=0, sticky="w", pady=(2, 2))
        self.email_var = tk.StringVar()
        self.ent_email = self._make_entry(card, self.email_var)
        self.ent_email.grid(row=0, column=1, columnspan=2, sticky="ew", padx=(12, 0), pady=(2, 2))

        self.lbl_email_hint = tk.Label(card, text="", bg=BG_CARD, fg=FG_MUTED, font=("Segoe UI", 8), anchor="w")
        self.lbl_email_hint.grid(row=1, column=1, columnspan=2, sticky="w", padx=(12, 0), pady=(0, 8))

        # Védett ZIP sor
        self.lbl_zip = tk.Label(card, text="", bg=BG_CARD, fg=FG_TEXT, font=("Segoe UI", 9, "bold"), anchor="w")
        self.lbl_zip.grid(row=2, column=0, sticky="w", pady=6)
        self.zip_var = tk.StringVar()
        self.ent_zip = self._make_entry(card, self.zip_var)
        self.ent_zip.grid(row=2, column=1, sticky="ew", padx=(12, 8), pady=6)
        self.btn_zip = self._make_secondary_button(card, self._pick_zip)
        self.btn_zip.grid(row=2, column=2, pady=6)

        # Célmappa sor
        self.lbl_dir = tk.Label(card, text="", bg=BG_CARD, fg=FG_TEXT, font=("Segoe UI", 9, "bold"), anchor="w")
        self.lbl_dir.grid(row=3, column=0, sticky="w", pady=6)
        self.dir_var = tk.StringVar()
        self.ent_dir = self._make_entry(card, self.dir_var)
        self.ent_dir.grid(row=3, column=1, sticky="ew", padx=(12, 8), pady=6)
        self.btn_dir = self._make_secondary_button(card, self._pick_dir)
        self.btn_dir.grid(row=3, column=2, pady=6)

        # Fő aktiváló gomb
        self.btn_activate = tk.Button(
            container,
            text="",
            command=self._activate,
            bg=ACCENT,
            fg="#ffffff",
            activebackground=ACCENT_HOVER,
            activeforeground="#ffffff",
            relief="flat",
            bd=0,
            cursor="hand2",
            font=("Segoe UI", 10, "bold"),
            pady=11,
        )
        self.btn_activate.pack(fill="x", pady=(12, 8))
        self.btn_activate.bind("<Enter>", lambda _e: self.btn_activate.config(bg=ACCENT_HOVER))
        self.btn_activate.bind("<Leave>", lambda _e: self.btn_activate.config(bg=ACCENT))

        # Haladássáv + állapot + HWID lábléc
        self.progress = ttk.Progressbar(container, mode="indeterminate", style="Accent.Horizontal.TProgressbar")
        self.progress.pack(fill="x", pady=(0, 6))

        footer = tk.Frame(container, bg=BG_MAIN)
        footer.pack(fill="x")

        self.status_var = tk.StringVar(value="")
        tk.Label(footer, textvariable=self.status_var, bg=BG_MAIN, fg=FG_MUTED, font=("Segoe UI", 9), anchor="w").pack(
            side="left", fill="x", expand=True
        )
        tk.Label(
            footer,
            text=f"HWID: {self.hwid[:10]}…",
            bg=BG_MAIN,
            fg="#6b7280",
            font=("Consolas", 8),
        ).pack(side="right")

        self._apply_lang()

    def _configure_styles(self) -> None:
        style = ttk.Style()
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure(
            "Dark.TCombobox",
            fieldbackground=BG_INPUT,
            background=BG_CARD,
            foreground=FG_TEXT,
            arrowcolor=FG_TEXT,
            bordercolor=BORDER,
            lightcolor=BORDER,
            darkcolor=BORDER,
        )
        style.configure(
            "Accent.Horizontal.TProgressbar",
            troughcolor=BG_CARD,
            background=ACCENT,
            bordercolor=BORDER,
            lightcolor=ACCENT,
            darkcolor=ACCENT,
        )

    def _make_entry(self, parent: tk.Widget, var: tk.StringVar) -> tk.Entry:
        return tk.Entry(
            parent,
            textvariable=var,
            bg=BG_INPUT,
            fg=FG_TEXT,
            insertbackground=FG_TEXT,
            relief="flat",
            highlightbackground=BORDER,
            highlightcolor=ACCENT,
            highlightthickness=1,
            font=("Segoe UI", 9),
        )

    def _make_secondary_button(self, parent: tk.Widget, cmd: object) -> tk.Button:
        return tk.Button(
            parent,
            text="",
            command=cmd,
            bg="#232936",
            fg=FG_TEXT,
            activebackground="#2e3647",
            activeforeground=FG_TEXT,
            relief="flat",
            bd=0,
            cursor="hand2",
            font=("Segoe UI", 9, "bold"),
            padx=12,
            pady=6,
        )

    def _t(self, key: str) -> str:
        return I18N.get(self.lang, I18N["en"])[key]

    def _apply_lang(self) -> None:
        self.root.title(self._t("title"))
        self.lbl_subtitle.config(text=self._t("subtitle"))
        self.lbl_lang.config(text=self._t("lang"))
        self.lbl_email.config(text=self._t("email"))
        self.lbl_email_hint.config(text=self._t("email_hint"))
        self.lbl_zip.config(text=self._t("zip_file"))
        self.lbl_dir.config(text=self._t("target_dir"))
        self.btn_zip.config(text=self._t("browse"))
        self.btn_dir.config(text=self._t("browse"))
        self.btn_activate.config(text=self._t("activate"))
        self.status_var.set(self._t("status_ready"))

    def _on_lang_change(self, _event: object) -> None:
        self.lang = self.lang_var.get() or "en"
        self._apply_lang()

    def _pick_zip(self) -> None:
        path = filedialog.askopenfilename(filetypes=[("ZIP files", "*.zip"), ("All files", "*.*")])
        if path:
            self.zip_var.set(path)

    def _pick_dir(self) -> None:
        path = filedialog.askdirectory()
        if path:
            self.dir_var.set(path)

    def _set_busy(self, busy: bool, status_text: str) -> None:
        self.status_var.set(status_text)
        state = "disabled" if busy else "normal"
        self.btn_activate.config(state=state)
        self.btn_zip.config(state=state)
        self.btn_dir.config(state=state)
        if busy:
            self.progress.start(12)
        else:
            self.progress.stop()
        self.root.update_idletasks()

    def _activate(self) -> None:
        email = self.email_var.get().strip()
        zip_str = self.zip_var.get().strip()
        dir_str = self.dir_var.get().strip()

        if not email or not zip_str or not dir_str:
            messagebox.showerror(self._t("title"), self._t("err_missing_fields"))
            return

        zip_path = Path(zip_str)
        if not zipfile.is_zipfile(zip_path):
            messagebox.showerror(self._t("title"), self._t("err_invalid_zip"))
            return

        manifest = read_manifest(zip_path)
        mod_id = str((manifest or {}).get("mod_id") or "").strip()
        if not mod_id:
            messagebox.showerror(self._t("title"), self._t("err_missing_manifest"))
            return

        required_tier = (manifest or {}).get("required_tier_id")
        self._set_busy(True, self._t("status_checking"))

        try:
            resp = requests.post(
                f"{SERVER_URL}/api/verify",
                json={
                    "patron_identifier": email,
                    "mod_id": mod_id,
                    "required_tier_id": required_tier,
                    "hwid": self.hwid,
                    "lang": self.lang,
                },
                timeout=20,
            )
            resp.raise_for_status()
            data = resp.json()
        except Exception as exc:
            self._set_busy(False, self._t("status_ready"))
            messagebox.showerror(self._t("title"), f"{self._t('err_network')} {exc}")
            return

        if not data.get("allowed"):
            reason = str(data.get("reason") or "")
            reason_map = {
                "unknown_mod": self._t("err_unknown_mod"),
                "no_active_sub": self._t("err_no_sub"),
                "hwid_limit": self._t("err_hwid"),
            }
            msg = reason_map.get(reason, f"{self._t('err_denied')} {reason or 'unknown'}")
            self._set_busy(False, self._t("status_ready"))
            messagebox.showerror("Access Denied", msg)
            return

        self.status_var.set(self._t("status_extracting"))
        self.root.update_idletasks()

        dest_path = Path(dir_str)
        extract_mod(zip_path, dest_path)
        self._set_busy(False, self._t("status_ready"))
        messagebox.showinfo(self._t("success_title"), self._t("success_msg").format(dest=str(dest_path)))


def main() -> None:
    root = tk.Tk()
    ActivatorApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
