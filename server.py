import os
import io
import json
import sqlite3
import hashlib
import zipfile
from datetime import datetime
from typing import Optional

from fastapi import FastAPI, HTTPException, Header, Request, UploadFile, File, Form
from fastapi.responses import HTMLResponse, StreamingResponse
from pydantic import BaseModel
from cryptography.fernet import Fernet

app = FastAPI(title="ModSafe Automatic Platform")
DB_PATH = os.environ.get("DB_PATH", "modsafe.db")
ADMIN_SECRET = os.environ.get("ADMIN_SECRET", "ADMIN123")
PATREON_WEBHOOK_SECRET = os.environ.get("PATREON_WEBHOOK_SECRET", "")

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
            required_tier_id TEXT,
            version TEXT NOT NULL,
            build_id TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS patrons (
            patron_key TEXT PRIMARY KEY,
            email TEXT,
            creator_name TEXT,
            tier_id TEXT,
            is_active INTEGER DEFAULT 1,
            max_devices INTEGER DEFAULT 2,
            updated_at TEXT NOT NULL
        )
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS activations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            patron_key TEXT NOT NULL,
            hwid TEXT NOT NULL,
            last_seen TEXT NOT NULL,
            UNIQUE(patron_key, hwid)
        )
    """)
    conn.commit()
    conn.close()


init_db()


class PatronVerifyReq(BaseModel):
    patron_identifier: str  # Patreon e-mail vagy azonosító
    mod_id: str
    hwid: str


def verify_patreon_signature(raw_body: bytes, signature_header: Optional[str]) -> bool:
    if not PATREON_WEBHOOK_SECRET:
        return True
    if not signature_header:
        return False
    import hmac
    expected = hmac.new(PATREON_WEBHOOK_SECRET.encode("utf-8"), raw_body, hashlib.md5).hexdigest()
    return hmac.compare_digest(expected, signature_header.strip())


@app.get("/", response_class=HTMLResponse)
def dashboard():
    return """
    <!DOCTYPE html>
    <html lang="hu">
    <head>
        <meta charset="UTF-8">
        <title>ModSafe - Automatikus Creator Felület</title>
        <style>
            body { font-family: Arial, sans-serif; background: #0f172a; color: #f8fafc; max-width: 860px; margin: 40px auto; padding: 20px; }
            .card { background: #1e293b; padding: 22px; border-radius: 10px; border: 1px solid #334155; }
            h1 { color: #38bdf8; margin-top: 0; }
            label { display: block; margin-top: 12px; font-weight: bold; }
            input, button { width: 100%; padding: 10px; margin-top: 6px; border-radius: 6px; border: 1px solid #475569; background: #0f172a; color: white; box-sizing: border-box; }
            button { background: #0284c7; border: none; font-weight: bold; cursor: pointer; margin-top: 18px; }
            button:hover { background: #0369a1; }
            .info { color: #94a3b8; font-size: 14px; margin-top: 8px; }
        </style>
    </head>
    <body>
        <h1>🛡️ ModSafe – Védett Mod Csomag Generáló</h1>
        <div class="card">
            <p>A creator feladata csak a védett csomag legenerálása. A tagságok ellenőrzését és a lemondások miatti tiltást automatikusan a ModSafe végzi.</p>
            <form action="/api/creator/build-release" method="post" enctype="multipart/form-data">
                <label>Creator / Admin jelszó:</label>
                <input type="password" name="admin_key" required>

                <label>Mod egyedi azonosítója (mod_id):</label>
                <input type="text" name="mod_id" placeholder="beamng_drift_pack" required>

                <label>Creator neve:</label>
                <input type="text" name="creator_name" placeholder="CreatorName" required>

                <label>Kötelező Patreon Tier ID (opcionális, ha bármelyik tier elég, hagyd üresen):</label>
                <input type="text" name="required_tier_id" placeholder="pl. 9876543">

                <label>Verzió:</label>
                <input type="text" name="version" value="1.0.0" required>

                <label>Mod fájl (.zip, .scs, .pak, stb.):</label>
                <input type="file" name="mod_file" required>

                <button type="submit">Védett Fájl Generálása (Patreonra feltöltéshez)</button>
            </form>
            <p class="info">Patreon Webhook URL: <code>/api/webhooks/patreon</code></p>
        </div>
    </body>
    </html>
    """


@app.post("/api/creator/build-release")
async def build_release(
    admin_key: str = Form(...),
    mod_id: str = Form(...),
    creator_name: str = Form(...),
    version: str = Form(...),
    required_tier_id: str = Form(""),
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
        INSERT OR REPLACE INTO mods (mod_id, creator_name, required_tier_id, version, build_id, created_at)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (mod_id, creator_name, required_tier_id.strip() or None, version, build_id, datetime.utcnow().isoformat()),
    )
    conn.commit()
    conn.close()

    manifest = {
        "protected_by": "ModSafe",
        "mod_id": mod_id,
        "creator": creator_name,
        "required_tier_id": required_tier_id.strip() or None,
        "version": version,
        "build_id": build_id,
        "original_filename": mod_file.filename,
    }

    zip_buffer = io.BytesIO()
    with zipfile.ZipFile(zip_buffer, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("modsafe_manifest.json", json.dumps(manifest, indent=2))
        zf.writestr("protected_mod.mgdata", encrypted_payload)

    zip_buffer.seek(0)
    safe_name = "".join(c for c in mod_id if c.isalnum() or c in ("_", "-")) or "mod"
    out_filename = f"{safe_name}_v{version}_MODSAFE_PROTECTED.zip"

    return StreamingResponse(
        zip_buffer,
        media_type="application/zip",
        headers={"Content-Disposition": f"attachment; filename={out_filename}"},
    )


@app.post("/api/webhooks/patreon")
async def patreon_webhook(
    request: Request,
    x_patreon_event: Optional[str] = Header(default=""),
    x_patreon_signature: Optional[str] = Header(default=None),
):
    """Automatikusan szinkronizálja a Patreon támogatói státuszt (aktiválás és automatikus tiltás lemondáskor)."""
    raw_body = await request.body()
    if not verify_patreon_signature(raw_body, x_patreon_signature):
        raise HTTPException(status_code=403, detail="Érvénytelen Patreon aláírás")

    payload = await request.json()
    data = payload.get("data", {})
    attributes = data.get("attributes", {})
    included = payload.get("included", [])

    email = (attributes.get("email") or "").strip().lower()
    if not email:
        for item in included:
            if item.get("type") == "user":
                found_email = (item.get("attributes", {}).get("email") or "").strip().lower()
                if found_email:
                    email = found_email
                    break

    if not email:
        raise HTTPException(status_code=400, detail="Hiányzó támogatói e-mail a webhook payloadban")

    tier_id = None
    tiers_rel = data.get("relationships", {}).get("currently_entitled_tiers", {}).get("data", [])
    if tiers_rel:
        tier_id = str(tiers_rel[0].get("id"))

    patron_status = (attributes.get("patron_status") or "").lower()
    event_name = (x_patreon_event or "").lower()

    is_active = 1
    if "delete" in event_name or patron_status in ("declined_patron", "former_patron"):
        is_active = 0

    conn = get_db()
    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO patrons (patron_key, email, tier_id, is_active, max_devices, updated_at)
        VALUES (?, ?, ?, ?, 2, ?)
        ON CONFLICT(patron_key) DO UPDATE SET
            tier_id = excluded.tier_id,
            is_active = excluded.is_active,
            updated_at = excluded.updated_at
        """,
        (email, email, tier_id, is_active, datetime.utcnow().isoformat()),
    )
    conn.commit()
    conn.close()

    return {"status": "synced", "email": email, "is_active": bool(is_active), "tier_id": tier_id}


@app.post("/api/verify")
def verify_patron_access(req: PatronVerifyReq):
    identifier = req.patron_identifier.strip().lower()

    conn = get_db()
    cur = conn.cursor()

    cur.execute("SELECT * FROM mods WHERE mod_id = ?", (req.mod_id,))
    mod_row = cur.fetchone()
    if not mod_row:
        conn.close()
        raise HTTPException(status_code=404, detail="Ismeretlen mod azonosító.")

    cur.execute("SELECT * FROM patrons WHERE patron_key = ?", (identifier,))
    patron = cur.fetchone()

    if not patron or patron["is_active"] != 1:
        conn.close()
        raise HTTPException(
            status_code=403,
            detail="Nincs aktív Patreon tagságod ehhez a modhoz (vagy a tagság lejárt/lemondásra került).",
        )

    required_tier = mod_row["required_tier_id"]
    if required_tier and patron["tier_id"] != required_tier:
        conn.close()
        raise HTTPException(
            status_code=403,
            detail="Ehhez a modhoz magasabb vagy más Patreon tier szükséges.",
        )

    cur.execute("SELECT hwid FROM activations WHERE patron_key = ?", (identifier,))
    hwids = [row["hwid"] for row in cur.fetchall()]

    now = datetime.utcnow().isoformat()
    if req.hwid in hwids:
        cur.execute(
            "UPDATE activations SET last_seen = ? WHERE patron_key = ? AND hwid = ?",
            (now, identifier, req.hwid),
        )
    else:
        if len(hwids) >= patron["max_devices"]:
            conn.close()
            raise HTTPException(
                status_code=403,
                detail=f"Elérted a maximális eszközlimitet ({patron['max_devices']} gép).",
            )
        cur.execute(
            "INSERT INTO activations (patron_key, hwid, last_seen) VALUES (?, ?, ?)",
            (identifier, req.hwid, now),
        )

    conn.commit()
    conn.close()

    return {
        "valid": True,
        "patron": identifier,
        "decrypt_key": CIPHER_KEY.decode("utf-8"),
    }
