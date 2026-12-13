import os
import json
import uuid
import hashlib
import zipfile
import platform
import tkinter as tk
from tkinter import filedialog, messagebox
import requests
from cryptography.fernet import Fernet

SERVER_URL = "https://IDE-IRD-A-RENDER-LINKEDET.onrender.com"


def get_machine_hwid() -> str:
    raw = f"{platform.node()}-{platform.machine()}-{uuid.getnode()}"
    return hashlib.sha256(raw.encode()).hexdigest()[:32]


def activate_mod():
    zip_path = entry_zip.get().strip()
    out_dir = entry_out.get().strip()
    patron_email = entry_email.get().strip()

    if not zip_path or not os.path.exists(zip_path):
        messagebox.showerror("Hiba", "Válaszd ki a letöltött védett mod fájlt (.zip)!")
        return
    if not out_dir:
        messagebox.showerror("Hiba", "Válaszd ki a célmappát!")
        return
    if not patron_email:
        messagebox.showerror("Hiba", "Add meg a Patreon-tagságodhoz tartozó e-mail címet!")
        return

    btn_activate.config(state="disabled", text="Automatikus jogosultság-ellenőrzés...")
    root.update()

    try:
        with zipfile.ZipFile(zip_path, "r") as zf:
            if "modsafe_manifest.json" not in zf.namelist() or "protected_mod.mgdata" not in zf.namelist():
                messagebox.showerror("Hiba", "Ez nem érvényes ModSafe védett csomag!")
                return

            manifest = json.loads(zf.read("modsafe_manifest.json").decode("utf-8"))
            encrypted_data = zf.read("protected_mod.mgdata")

        hwid = get_machine_hwid()
        resp = requests.post(
            f"{SERVER_URL.rstrip('/')}/api/verify",
            json={
                "patron_identifier": patron_email,
                "mod_id": manifest["mod_id"],
                "hwid": hwid,
            },
            timeout=60,
        )

        if resp.status_code != 200:
            detail = resp.json().get("detail", "A tagság ellenőrzése sikertelen.")
            messagebox.showerror("Hozzáférés megtagadva", detail)
            return

        data = resp.json()
        cipher = Fernet(data["decrypt_key"].encode("utf-8"))
        decrypted_bytes = cipher.decrypt(encrypted_data)

        os.makedirs(out_dir, exist_ok=True)
        final_file = os.path.join(out_dir, manifest["original_filename"])
        with open(final_file, "wb") as f:
            f.write(decrypted_bytes)

        messagebox.showinfo(
            "Sikeres aktiválás!",
            f"Sikeres tagság-ellenőrzés ({data['patron']})!\nA mod telepítve ide:\n{final_file}",
        )

    except Exception as e:
        messagebox.showerror("Hiba történt", str(e))
    finally:
        btn_activate.config(state="normal", text="Aktiválás és Telepítés")


def browse_zip():
    path = filedialog.askopenfilename(filetypes=[("ZIP csomagok", "*.zip")])
    if path:
        entry_zip.delete(0, tk.END)
        entry_zip.insert(0, path)


def browse_out():
    path = filedialog.askdirectory()
    if path:
        entry_out.delete(0, tk.END)
        entry_out.insert(0, path)


root = tk.Tk()
root.title("ModSafe - Automatikus Aktiváló")
root.geometry("500x300")
root.resizable(False, False)

tk.Label(root, text="1. Patreonról letöltött védett mod (.zip):").pack(anchor="w", padx=20, pady=(15, 2))
frame_zip = tk.Frame(root)
frame_zip.pack(fill="x", padx=20)
entry_zip = tk.Entry(frame_zip)
entry_zip.pack(side="left", fill="x", expand=True)
tk.Button(frame_zip, text="Tallózás...", command=browse_zip).pack(side="right", padx=(5, 0))

tk.Label(root, text="2. Játék Mods mappa:").pack(anchor="w", padx=20, pady=(10, 2))
frame_out = tk.Frame(root)
frame_out.pack(fill="x", padx=20)
entry_out = tk.Entry(frame_out)
entry_out.pack(side="left", fill="x", expand=True)
tk.Button(frame_out, text="Mappa...", command=browse_out).pack(side="right", padx=(5, 0))

tk.Label(root, text="3. Patreon e-mail címed (automatikus tagság-ellenőrzés):").pack(anchor="w", padx=20, pady=(10, 2))
entry_email = tk.Entry(root)
entry_email.pack(fill="x", padx=20)

btn_activate = tk.Button(
    root,
    text="Aktiválás és Telepítés",
    command=activate_mod,
    bg="#0284c7",
    fg="white",
    font=("Arial", 10, "bold"),
    height=2,
)
btn_activate.pack(fill="x", padx=20, pady=20)

root.mainloop()
