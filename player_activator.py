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

I18N = {
    "en": {
        "title": "ModSafe Activator",
        "lang": "Language:",
        "email": "Patreon Email:",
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
        "lang": "Nyelv:",
        "email": "Patreon e-mail cím:",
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
        "lang": "Sprache:",
        "email": "Patreon-E-Mail:",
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
        "lang": "Idioma:",
        "email": "Correo de Patreon:",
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
        "lang": "Langue :",
        "email": "E-mail Patreon :",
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
        self.lang = "hu"
        self.hwid = get_hwid()

        self.root.geometry("560x290")
        self.root.resizable(False, False)

        pad = {"padx": 12, "pady": 6}

        top = tk.Frame(root)
        top.pack(fill="x", **pad)
        self.lbl_lang = tk.Label(top, text="")
        self.lbl_lang.pack(side="left")

        self.lang_var = tk.StringVar(value=self.lang)
        self.lang_combo = ttk.Combobox(
            top,
            textvariable=self.lang_var,
            values=["en", "hu", "de", "es", "fr"],
            width=6,
            state="readonly",
        )
        self.lang_combo.pack(side="left", padx=6)
        self.lang_combo.bind("<<ComboboxSelected>>", self._on_lang_change)

        grid = tk.Frame(root)
        grid.pack(fill="x", padx=12)
        grid.columnconfigure(1, weight=1)

        self.lbl_email = tk.Label(grid, text="")
        self.lbl_email.grid(row=0, column=0, sticky="w", pady=5)
        self.email_var = tk.StringVar()
        tk.Entry(grid, textvariable=self.email_var).grid(row=0, column=1, columnspan=2, sticky="ew", pady=5, padx=(8, 0))

        self.lbl_zip = tk.Label(grid, text="")
        self.lbl_zip.grid(row=1, column=0, sticky="w", pady=5)
        self.zip_var = tk.StringVar()
        tk.Entry(grid, textvariable=self.zip_var).grid(row=1, column=1, sticky="ew", pady=5, padx=(8, 6))
        self.btn_zip = tk.Button(grid, text="", command=self._pick_zip)
        self.btn_zip.grid(row=1, column=2, pady=5)

        self.lbl_dir = tk.Label(grid, text="")
        self.lbl_dir.grid(row=2, column=0, sticky="w", pady=5)
        self.dir_var = tk.StringVar()
        tk.Entry(grid, textvariable=self.dir_var).grid(row=2, column=1, sticky="ew", pady=5, padx=(8, 6))
        self.btn_dir = tk.Button(grid, text="", command=self._pick_dir)
        self.btn_dir.grid(row=2, column=2, pady=5)

        self.btn_activate = tk.Button(root, text="", command=self._activate, height=2)
        self.btn_activate.pack(fill="x", padx=12, pady=(12, 6))

        self.status_var = tk.StringVar(value="")
        tk.Label(root, textvariable=self.status_var, anchor="w").pack(fill="x", padx=12, pady=(2, 8))

        self._apply_lang()

    def _t(self, key: str) -> str:
        return I18N.get(self.lang, I18N["en"])[key]

    def _apply_lang(self) -> None:
        self.root.title(self._t("title"))
        self.lbl_lang.config(text=self._t("lang"))
        self.lbl_email.config(text=self._t("email"))
        self.lbl_zip.config(text=self._t("zip_file"))
        self.lbl_dir.config(text=self._t("target_dir"))
        self.btn_zip.config(text=self._t("browse"))
        self.btn_dir.config(text=self._t("browse"))
        self.btn_activate.config(text=self._t("activate"))
        self.status_var.set(self._t("status_ready"))

    def _on_lang_change(self, _event: object) -> None:
        self.lang = self.lang_var.get() or "hu"
        self._apply_lang()

    def _pick_zip(self) -> None:
        path = filedialog.askopenfilename(filetypes=[("ZIP files", "*.zip"), ("All files", "*.*")])
        if path:
            self.zip_var.set(path)

    def _pick_dir(self) -> None:
        path = filedialog.askdirectory()
        if path:
            self.dir_var.set(path)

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
        self.status_var.set(self._t("status_checking"))
        self.root.update_idletasks()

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
            self.status_var.set(self._t("status_ready"))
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
            self.status_var.set(self._t("status_ready"))
            messagebox.showerror("Access Denied", msg)
            return

        self.status_var.set(self._t("status_extracting"))
        self.root.update_idletasks()

        dest_path = Path(dir_str)
        extract_mod(zip_path, dest_path)
        self.status_var.set(self._t("status_ready"))
        messagebox.showinfo(self._t("success_title"), self._t("success_msg").format(dest=str(dest_path)))


def main() -> None:
    root = tk.Tk()
    ActivatorApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
