import os
import io
import json
import sqlite3
import secrets
import hashlib
import zipfile
from datetime import datetime

from fastapi import FastAPI, HTTPException, Header, UploadFile, File, Form
from fastapi.responses import HTMLResponse, StreamingResponse
from pydantic import BaseModel
from cryptography.fernet import Fernet

app = FastAPI(title="ModGuard Platform")
DB_PATH = os.environ.get("DB_PATH", "modguard.db")
ADMIN_SECRET = os.environ.get("ADMIN_SECRET", "ADMIN123")

# Titkosító kulcs betöltése környezeti változóból vagy helyi fájlból
env_cipher_key = os.environ.get("MASTER_CIPHER_KEY")
if env_cipher_key:
    CIPHER_KEY = env_cipher_key.encode("utf-8")
else:
    KEY_FILE = "master_cipher.key"
    if os.path.exists(KEY_FILE):
        with open(KEY_FILE, "rb") as kf:
            CIPHER_KEY = kf.read()
    else:
        CIPHER_KEY = Fernet.generate_key()
        with open(KEY_FILE, "wb") as kf:
            kf.write(CIPHER_KEY)

cipher = Fernet(CIPHER_KEY)


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS mods (
            mod_id TEXT PRIMARY KEY,
            creator_name TEXT NOT NULL,
            version TEXT NOT NULL,
            build_id TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS licenses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            license_key TEXT UNIQUE NOT NULL,
            mod_id TEXT NOT NULL,
            buyer_name TEXT NOT NULL,
            max_devices INTEGER DEFAULT 2,
            is_banned INTEGER DEFAULT 0,
            created_at TEXT NOT NULL
        )
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS activations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            license_key TEXT NOT NULL,
            hwid TEXT NOT NULL,
            last_seen TEXT NOT NULL,
            UNIQUE(license_key, hwid)
        )
    """)
    conn.commit()
    conn.close()


init_db()


class CreateLicenseReq(BaseModel):
    mod_id: str
    buyer_name: str
    max_devices: int = 2


class VerifyReq(BaseModel):
    license_key: str
    mod_id: str
    hwid: str


@app.get("/", response_class=HTMLResponse)
def dashboard():
    return """
    <!DOCTYPE html>
    <html lang="hu">
    <head>
        <meta charset="UTF-8">
        <title>ModGuard - Modkészítői Vezérlőpult</title>
        <style>
            body { font-family: Arial, sans-serif; background: #0f172a; color: #f8fafc; max-width: 900px; margin: 40px auto; padding: 20px; }
            .card { background: #1e293b; padding: 20px; border-radius: 10px; margin-bottom: 24px; border: 1px solid #334155; }
            h1, h2 { color: #38bdf8; margin-top: 0; }
            label { display: block; margin-top: 12px; font-weight: bold; }
            input, button { width: 100%; padding: 10px; margin-top: 6px; border-radius: 6px; border: 1px solid #475569; background: #0f172a; color: white; box-sizing: border-box; }
            button { background: #0284c7; border: none; font-weight: bold; cursor: pointer; margin-top: 16px; }
            button:hover { background: #0369a1; }
            .danger { background: #dc2626; }
            .danger:hover { background: #b91c1c; }
            pre { background: #020617; padding: 12px; border-radius: 6px; overflow-x: auto; color: #4ade80; }
        </style>
    </head>
    <body>
        <h1>🛡️ ModGuard - Védett Patreon Csomag & Licenc Kezelő</h1>

        <div class="card">
            <h2>1. Új védett mod generálása (Patreonra feltöltéshez)</h2>
            <p>Töltsd fel az eredeti mod fájlt (.zip, .scs, .pak, .rar, stb.). A rendszer titkosítja és becsomagolja.</p>
            <form action="/api/creator/build-release" method="post" enctype="multipart/form-data">
                <label>Admin / Készítői jelszó:</label>
                <input type="password" name="admin_key" required>

                <label>Mod egyedi azonosítója (pl. ets2_scania_v1 vagy beamng_gtr):</label>
                <input type="text" name="mod_id" placeholder="beamng_drift_pack" required>

                <label>Készítő neve:</label>
                <input type="text" name="creator_name" placeholder="KeszitoNeve" required>

                <label>Verzió:</label>
                <input type="text" name="version" value="1.0.0" required>

                <label>Mod fájl kiválasztása (.zip, .scs, .pak, stb.):</label>
                <input type="file" name="mod_file" required>

                <button type="submit">Védett Patreon Csomag Generálása és Letöltése</button>
            </form>
        </div>

        <div class="card">
            <h2>2. Licenckulcs generálása vásárlónak</h2>
            <label>Admin jelszó:</label>
            <input type="password" id="lic_admin">
            <label>Mod azonosító (mod_id):</label>
            <input type="text" id="lic_mod_id" placeholder="beamng_drift_pack">
            <label>Vásárló neve / Patreon tag:</label>
            <input type="text" id="lic_buyer" placeholder="PatreonTag01">
            <label>Max engedélyezett PC-k száma:</label>
            <input type="number" id="lic_devices" value="2">
            <button onclick="createLicense()">Licenckulcs Létrehozása</button>
            <pre id="lic_result">Itt jelenik meg a generált kulcs...</pre>
        </div>

        <div class="card">
            <h2>3. Szivárogtató kulcs azonnali tiltása (Ban)</h2>
            <label>Admin jelszó:</label>
            <input type="password" id="ban_admin">
            <label>Tiltandó licenckulcs:</label>
            <input type="text" id="ban_key" placeholder="MG-XXXX-XXXX-XXXX">
            <button class="danger" onclick="banLicense()">Licenc Tiltása</button>
            <pre id="ban_result">Státusz...</pre>
        </div>

        <script>
            async function createLicense() {
                const res = await fetch('/api/admin/create-license', {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                        'x-admin-key': document.getElementById('lic_admin').value
                    },
                    body: JSON.stringify({
                        mod_id: document.getElementById('lic_mod_id').value,
                        buyer_name: document.getElementById('lic_buyer').value,
                        max_devices: parseInt(document.getElementById('lic_devices').value)
                    })
                });
                const data = await res.json();
                document.getElementById('lic_result').textContent = JSON.stringify(data, null, 2);
            }

            async function banLicense() {
                const key = document.getElementById('ban_key').value.trim();
                const res = await fetch('/api/admin/ban/' + encodeURIComponent(key), {
                    method: 'POST',
                    headers: { 'x-admin-key': document.getElementById('ban_admin').value }
                });
                const data = await res.json();
                document.getElementById('ban_result').textContent = JSON.stringify(data, null, 2);
            }
        </script>
    </body>
    </html>
    """


@app.post("/api/creator/build-release")
async def build_release(
    admin_key: str = Form(...),
    mod_id: str = Form(...),
    creator_name: str = Form(...),
    version: str = Form(...),
    mod_file: UploadFile = File(...),
):
    if admin_key != ADMIN_SECRET:
        raise HTTPException(status_code=403, detail="Érvénytelen admin kulcs!")

    raw_bytes = await mod_file.read()
    encrypted_payload = cipher.encrypt(raw_bytes)

    build_id = hashlib.sha256(f"{mod_id}:{version}:{datetime.utcnow().isoformat()}".encode()).hexdigest()[:16]

    conn = get_db()
    cur = conn.cursor()
    cur.execute(
        """
        INSERT OR REPLACE INTO mods (mod_id, creator_name, version, build_id, created_at)
        VALUES (?, ?, ?, ?, ?)
        """,
        (mod_id, creator_name, version, build_id, datetime.utcnow().isoformat()),
    )
    conn.commit()
    conn.close()

    manifest = {
        "protected_by": "ModGuard",
        "mod_id": mod_id,
        "creator": creator_name,
        "version": version,
        "build_id": build_id,
        "original_filename": mod_file.filename,
    }

    zip_buffer = io.BytesIO()
    with zipfile.ZipFile(zip_buffer, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("modguard_manifest.json", json.dumps(manifest, indent=2))
        zf.writestr("protected_mod.mgdata", encrypted_payload)
        zf.writestr(
            "TELEPITES_OLVASD_EL.txt",
            f"Mod: {mod_id} (v{version}) - Keszito: {creator_name}\n"
            "Ez a fajl vedett. A kibontashoz es telepiteshez hasznald a ModGuard Aktivator programot a licenckulcsoddal!\n",
        )

    zip_buffer.seek(0)
    safe_name = "".join(c for c in mod_id if c.isalnum() or c in ("_", "-")) or "mod"
    out_filename = f"{safe_name}_v{version}_PATREON_PROTECTED.zip"

    return StreamingResponse(
        zip_buffer,
        media_type="application/zip",
        headers={"Content-Disposition": f"attachment; filename={out_filename}"},
    )


@app.post("/api/admin/create-license")
def create_license(req: CreateLicenseReq, x_admin_key: str = Header(...)):
    if x_admin_key != ADMIN_SECRET:
        raise HTTPException(status_code=403, detail="Érvénytelen admin kulcs")

    key = f"MG-{secrets.token_hex(4).upper()}-{secrets.token_hex(4).upper()}-{secrets.token_hex(4).upper()}"
    conn = get_db()
    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO licenses (license_key, mod_id, buyer_name, max_devices, created_at)
        VALUES (?, ?, ?, ?, ?)
        """,
        (key, req.mod_id, req.buyer_name, req.max_devices, datetime.utcnow().isoformat()),
    )
    conn.commit()
    conn.close()
    return {"status": "ok", "license_key": key, "mod_id": req.mod_id, "buyer": req.buyer_name}


@app.post("/api/admin/ban/{license_key}")
def ban_license(license_key: str, x_admin_key: str = Header(...)):
    if x_admin_key != ADMIN_SECRET:
        raise HTTPException(status_code=403, detail="Érvénytelen admin kulcs")

    conn = get_db()
    cur = conn.cursor()
    cur.execute("UPDATE licenses SET is_banned = 1 WHERE license_key = ?", (license_key,))
    conn.commit()
    conn.close()
    return {"status": "banned", "license_key": license_key}


@app.post("/api/verify")
def verify_and_unlock(req: VerifyReq):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT * FROM licenses WHERE license_key = ? AND mod_id = ?", (req.license_key, req.mod_id))
    lic = cur.fetchone()

    if not lic:
        conn.close()
        raise HTTPException(status_code=404, detail="Érvénytelen licenckulcs ehhez a modhoz!")

    if lic["is_banned"] == 1:
        conn.close()
        raise HTTPException(status_code=403, detail="Ez a licenckulcs tiltva lett visszaélés miatt!")

    cur.execute("SELECT hwid FROM activations WHERE license_key = ?", (req.license_key,))
    hwids = [row["hwid"] for row in cur.fetchall()]

    now = datetime.utcnow().isoformat()
    if req.hwid in hwids:
        cur.execute(
            "UPDATE activations SET last_seen = ? WHERE license_key = ? AND hwid = ?",
            (now, req.license_key, req.hwid),
        )
    else:
        if len(hwids) >= lic["max_devices"]:
            conn.close()
            raise HTTPException(
                status_code=403,
                detail=f"Elérted a maximális eszközlimitet ({lic['max_devices']} számítógép)!",
            )
        cur.execute(
            "INSERT INTO activations (license_key, hwid, last_seen) VALUES (?, ?, ?)",
            (req.license_key, req.hwid, now),
        )

    conn.commit()
    conn.close()

    return {
        "valid": True,
        "buyer": lic["buyer_name"],
        "decrypt_key": CIPHER_KEY.decode("utf-8"),
    }