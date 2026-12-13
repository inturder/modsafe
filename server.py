import hashlib
import hmac
import io
import json
import os
import secrets
import sqlite3
import tempfile
import zipfile
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

import httpx
from fastapi import FastAPI, File, Form, Header, HTTPException, Request, UploadFile
from fastapi.responses import HTMLResponse, RedirectResponse, StreamingResponse
from pydantic import BaseModel
from starlette.middleware.sessions import SessionMiddleware

APP_TITLE = "ModSafe Server"
ADMIN_SECRET = os.environ.get("ADMIN_SECRET", "change-me-admin-secret")
PATREON_WEBHOOK_SECRET = os.environ.get("PATREON_WEBHOOK_SECRET", "")
PATREON_CLIENT_ID = os.environ.get("PATREON_CLIENT_ID", "")
PATREON_CLIENT_SECRET = os.environ.get("PATREON_CLIENT_SECRET", "")
PATREON_REDIRECT_URI = os.environ.get(
    "PATREON_REDIRECT_URI",
    "https://modsafe.onrender.com/auth/patreon/callback",
)
MODSAFE_ACCESS_TIER_ID = os.environ.get("MODSAFE_ACCESS_TIER_ID", "free")
SESSION_SECRET = os.environ.get("SESSION_SECRET", secrets.token_hex(32))
DB_PATH = Path(os.environ.get("MODSAFE_DB_PATH", "modsafe.db"))
DEFAULT_MAX_DEVICES = int(os.environ.get("MODSAFE_MAX_DEVICES", "2"))

app = FastAPI(title=APP_TITLE)
app.add_middleware(
    SessionMiddleware,
    secret_key=SESSION_SECRET,
    https_only=True,
    same_site="lax",
)


def get_db() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with get_db() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS mods (
                mod_id TEXT PRIMARY KEY,
                creator_name TEXT NOT NULL,
                version TEXT NOT NULL DEFAULT '1.0.0',
                required_tier_id TEXT,
                max_devices INTEGER NOT NULL DEFAULT 2
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS members (
                email TEXT PRIMARY KEY,
                is_active INTEGER NOT NULL DEFAULT 0,
                tier_id TEXT,
                status TEXT NOT NULL DEFAULT 'inactive'
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS activations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                email TEXT NOT NULL,
                mod_id TEXT NOT NULL,
                hwid TEXT NOT NULL,
                UNIQUE(email, mod_id, hwid)
            )
            """
        )
        conn.commit()


@app.on_event("startup")
def on_startup() -> None:
    init_db()


class VerifyRequest(BaseModel):
    patron_identifier: str
    mod_id: str
    required_tier_id: str | None = None
    hwid: str
    lang: str | None = "en"


def _has_modsafe_access(request: Request) -> bool:
  auth = request.session.get("modsafe_auth") or {}
  if not MODSAFE_ACCESS_TIER_ID:
    return False
  if str(MODSAFE_ACCESS_TIER_ID).strip().lower() == "free":
    return bool(auth.get("allowed"))
  return bool(auth.get("allowed")) and str(
      auth.get("tier_id") or ""
  ) == str(MODSAFE_ACCESS_TIER_ID)


def _extract_email_and_status(payload: dict[str, Any], event_name: str) -> tuple[str | None, bool, str | None]:
    data = payload.get("data") or {}
    attrs = data.get("attributes") or {}
    included = payload.get("included") or []

    email = attrs.get("email")
    tier_id = None

    rel_tier = ((data.get("relationships") or {}).get("currently_entitled_tiers") or {}).get("data") or []
    if rel_tier and isinstance(rel_tier, list):
        tier_id = str(rel_tier[0].get("id")) if rel_tier[0].get("id") else None

    for item in included:
        if not isinstance(item, dict):
            continue
        item_type = item.get("type")
        item_attrs = item.get("attributes") or {}
        if item_type == "user" and not email and item_attrs.get("email"):
            email = item_attrs.get("email")
        if item_type == "tier" and not tier_id and item.get("id"):
            tier_id = str(item.get("id"))

    if not email and isinstance(payload.get("email"), str):
        email = payload.get("email")

    normalized_email = email.strip().lower() if isinstance(email, str) and email.strip() else None

    if "delete" in event_name:
        return normalized_email, False, tier_id

    patron_status = str(attrs.get("patron_status") or payload.get("patron_status") or "").lower()
    last_charge_status = str(attrs.get("last_charge_status") or "").lower()
    is_active = patron_status == "active_patron"
    if not patron_status and event_name in {"members:pledge:create", "members:pledge:update", "members:create"}:
        is_active = last_charge_status not in {"declined", "fraud"}

    return normalized_email, is_active, tier_id


def _verify_patreon_signature(raw_body: bytes, signature_header: str | None) -> bool:
    if not PATREON_WEBHOOK_SECRET:
        return True
    if not signature_header:
        return False
    expected = hmac.new(
        PATREON_WEBHOOK_SECRET.encode("utf-8"),
        raw_body,
        hashlib.md5,
    ).hexdigest()
    return hmac.compare_digest(expected, signature_header.strip())


@app.get("/auth/patreon/login")
def patreon_login(request: Request) -> RedirectResponse:
    if not PATREON_CLIENT_ID:
        raise HTTPException(status_code=500, detail="PATREON_CLIENT_ID missing")
    state = secrets.token_urlsafe(24)
    request.session["oauth_state"] = state
    query = urlencode(
        {
            "response_type": "code",
            "client_id": PATREON_CLIENT_ID,
            "redirect_uri": PATREON_REDIRECT_URI,
            "scope": "identity identity[email] identity.memberships",
            "state": state,
        }
    )
    return RedirectResponse(f"https://www.patreon.com/oauth2/authorize?{query}")


@app.get("/auth/patreon/callback")
async def patreon_callback(request: Request, code: str | None = None, state: str | None = None) -> HTMLResponse:
    expected_state = request.session.pop("oauth_state", None)
    if not code or not state or state != expected_state:
        raise HTTPException(status_code=400, detail="Invalid OAuth state or code")

    async with httpx.AsyncClient(timeout=15.0) as client:
        token_resp = await client.post(
            "https://www.patreon.com/api/oauth2/token",
            data={
                "code": code,
                "grant_type": "authorization_code",
                "client_id": PATREON_CLIENT_ID,
                "client_secret": PATREON_CLIENT_SECRET,
                "redirect_uri": PATREON_REDIRECT_URI,
            },
        )
        token_resp.raise_for_status()
        access_token = token_resp.json().get("access_token")
        if not access_token:
            raise HTTPException(status_code=401, detail="Failed to obtain Patreon access token")

        me_resp = await client.get(
            "https://www.patreon.com/api/oauth2/v2/identity",
            params={
                "include": "memberships,memberships.currently_entitled_tiers",
                "fields[user]": "email,full_name",
                "fields[member]": "patron_status,last_charge_status",
            },
            headers={"Authorization": f"Bearer {access_token}"},
        )
        me_resp.raise_for_status()
        me_data = me_resp.json()

    included = me_data.get("included") or []
    matched_tier: str | None = None
    is_active_member = False

    for item in included:
        if not isinstance(item, dict) or item.get("type") != "member":
            continue
        attrs = item.get("attributes") or {}
        status = str(attrs.get("patron_status") or "").lower()
        charge_status = str(attrs.get("last_charge_status") or "").lower()
        if status != "active_patron" or charge_status in {"declined", "fraud"}:
            continue

        tiers = (((item.get("relationships") or {}).get("currently_entitled_tiers") or {}).get("data")) or []
        for t in tiers:
            tid = str(t.get("id") or "")
            if tid and tid == str(MODSAFE_ACCESS_TIER_ID):
                matched_tier = tid
                is_active_member = True
                break
        if is_active_member:
            break

    request.session["modsafe_auth"] = {
        "allowed": is_active_member,
        "tier_id": matched_tier,
    }

    if is_active_member:
        return RedirectResponse(url="/", status_code=302)

    return HTMLResponse(
        content="<h3>Hozzáférés megtagadva</h3><p>Ehhez a felülethez aktív <b>ModSafe Access</b> tagság szükséges.</p>",
        status_code=403,
    )


@app.post("/api/webhooks/patreon")
async def patreon_webhook(
    request: Request,
    x_patreon_event: str | None = Header(default=None, alias="X-Patreon-Event"),
    x_patreon_signature: str | None = Header(default=None, alias="X-Patreon-Signature"),
) -> dict[str, Any]:
    raw_body = await request.body()
    if not _verify_patreon_signature(raw_body, x_patreon_signature):
        raise HTTPException(status_code=403, detail="Invalid Patreon signature")

    try:
        payload = json.loads(raw_body.decode("utf-8")) if raw_body else {}
    except Exception:
        payload = {}

    event_name = (x_patreon_event or payload.get("event") or "unknown").strip().lower()
    email, is_active, tier_id = _extract_email_and_status(payload, event_name)

    if email:
        status_label = "active" if is_active else "inactive"
        with get_db() as conn:
            conn.execute(
                """
                INSERT INTO members (email, is_active, tier_id, status)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(email) DO UPDATE SET
                    is_active = excluded.is_active,
                    tier_id = COALESCE(excluded.tier_id, members.tier_id),
                    status = excluded.status
                """,
                (email, 1 if is_active else 0, tier_id, status_label),
            )
            conn.commit()

    return {
        "ok": True,
        "event": event_name,
        "email_updated": email,
        "is_active": is_active,
    }


@app.post("/api/creator/build-release")
async def build_release(
    admin_key: str = Form(...),
    mod_id: str = Form(...),
    creator_name: str = Form(...),
    version: str = Form("1.0.0"),
    required_tier_id: str = Form(""),
    max_devices: int = Form(DEFAULT_MAX_DEVICES),
    mod_file: UploadFile = File(...),
) -> StreamingResponse:
    if admin_key != ADMIN_SECRET:
        raise HTTPException(status_code=401, detail="Invalid admin key")

    clean_mod_id = mod_id.strip()
    clean_creator = creator_name.strip()
    clean_version = version.strip() or "1.0.0"
    clean_tier = required_tier_id.strip() or None
    safe_devices = max(1, int(max_devices))

    if not clean_mod_id or not clean_creator:
        raise HTTPException(status_code=400, detail="mod_id and creator_name are required")

    with get_db() as conn:
        conn.execute(
            """
            INSERT INTO mods (mod_id, creator_name, version, required_tier_id, max_devices)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(mod_id) DO UPDATE SET
                creator_name = excluded.creator_name,
                version = excluded.version,
                required_tier_id = excluded.required_tier_id,
                max_devices = excluded.max_devices
            """,
            (clean_mod_id, clean_creator, clean_version, clean_tier, safe_devices),
        )
        conn.commit()

    manifest = {
        "mod_id": clean_mod_id,
        "creator_name": clean_creator,
        "version": clean_version,
        "required_tier_id": clean_tier,
    }

    upload_bytes = await mod_file.read()
    zip_buffer = io.BytesIO()

    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        raw_upload = tmp_path / (Path(mod_file.filename or "mod_upload.bin").name)
        raw_upload.write_bytes(upload_bytes)

        with zipfile.ZipFile(zip_buffer, "w", compression=zipfile.ZIP_DEFLATED) as out_zip:
            out_zip.writestr("modsafe_manifest.json", json.dumps(manifest, indent=2))
            if zipfile.is_zipfile(raw_upload):
                with zipfile.ZipFile(raw_upload, "r") as src_zip:
                    for info in src_zip.infolist():
                        if info.filename == "modsafe_manifest.json":
                            continue
                        if info.is_dir():
                            out_zip.writestr(info, b"")
                        else:
                            out_zip.writestr(info, src_zip.read(info.filename))
            else:
                out_zip.write(raw_upload, arcname=raw_upload.name)

    zip_buffer.seek(0)
    out_filename = f"{clean_mod_id}_v{clean_version}_MODSAFE_PROTECTED.zip"
    return StreamingResponse(
        zip_buffer,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{out_filename}"'},
    )


@app.post("/api/verify")
def verify_access(req: VerifyRequest) -> dict[str, Any]:
    email = req.patron_identifier.strip().lower()
    mod_id = req.mod_id.strip()
    hwid = req.hwid.strip()

    with get_db() as conn:
        mod_row = conn.execute("SELECT * FROM mods WHERE mod_id = ?", (mod_id,)).fetchone()
        if not mod_row:
            return {"allowed": False, "reason": "unknown_mod"}

        member_row = conn.execute("SELECT * FROM members WHERE email = ?", (email,)).fetchone()
        if not member_row or not member_row["is_active"]:
            return {"allowed": False, "reason": "no_active_sub"}

        needed_tier = (req.required_tier_id or mod_row["required_tier_id"] or "").strip()
        if needed_tier and str(member_row["tier_id"] or "").strip() != needed_tier:
            return {"allowed": False, "reason": "no_active_sub"}

        existing = conn.execute(
            "SELECT 1 FROM activations WHERE email = ? AND mod_id = ? AND hwid = ?",
            (email, mod_id, hwid),
        ).fetchone()

        if not existing:
            count_row = conn.execute(
                "SELECT COUNT(*) AS cnt FROM activations WHERE email = ? AND mod_id = ?",
                (email, mod_id),
            ).fetchone()
            current_count = int(count_row["cnt"]) if count_row else 0
            limit_count = int(mod_row["max_devices"] or DEFAULT_MAX_DEVICES)
            if current_count >= limit_count:
                return {"allowed": False, "reason": "hwid_limit"}

            conn.execute(
                "INSERT INTO activations (email, mod_id, hwid) VALUES (?, ?, ?)",
                (email, mod_id, hwid),
            )
            conn.commit()

    return {"allowed": True, "reason": "ok", "mod_id": mod_id}


@app.get("/", response_class=HTMLResponse)
def dashboard(request: Request) -> HTMLResponse:
    if not _has_modsafe_access(request):
        return HTMLResponse(
            content=(
                "<h3>ModSafe – ModSafe Access szükséges</h3>"
                "<p>A csomaggeneráló csak aktív <b>ModSafe Access</b> tierrel érhető el.</p>"
                '<a href="/auth/patreon/login">Belépés Patreonnal</a>'
            ),
            status_code=403,
        )

    return HTMLResponse(
        content="""<!DOCTYPE html>
<html lang="hu">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>ModSafe</title>
  <style>
    body { font-family: system-ui, -apple-system, sans-serif; max-width: 760px; margin: 32px auto; padding: 0 16px; background: #111318; color: #f3f4f6; }
    .top-bar { display: flex; justify-content: space-between; align-items: center; gap: 12px; margin-bottom: 24px; }
    .card { background: #1a1e26; border: 1px solid #2b313c; border-radius: 10px; padding: 20px; }
    .field { margin-bottom: 14px; }
    label { display: block; margin-bottom: 6px; font-weight: 600; }
    label.inline { display: inline-flex; align-items: center; gap: 8px; margin: 0; font-weight: 500; }
    input, select { width: 100%; box-sizing: border-box; padding: 10px 12px; border-radius: 8px; border: 1px solid #374151; background: #0f1217; color: #f9fafb; }
    select { width: auto; }
    button { background: #2563eb; color: #fff; border: none; border-radius: 8px; padding: 12px 18px; font-size: 15px; font-weight: 600; cursor: pointer; width: 100%; }
    button:hover { background: #1d4ed8; }
    .status { margin-top: 14px; font-size: 14px; color: #93c5fd; }
  </style>
</head>
<body>
  <div class="top-bar">
    <h1 id="ui-title">ModSafe – Védett Mod Csomag Generáló</h1>
    <label class="inline" for="langSelect">
      <span id="ui-lang-label">Nyelv:</span>
      <select id="langSelect">
        <option value="en">English (EN)</option>
        <option value="hu">Magyar (HU)</option>
        <option value="de">Deutsch (DE)</option>
        <option value="es">Español (ES)</option>
        <option value="fr">Français (FR)</option>
      </select>
    </label>
  </div>

  <div class="card">
    <form id="buildForm" action="/api/creator/build-release" method="post" enctype="multipart/form-data">
      <div class="field">
        <label id="lbl-admin-key" for="admin_key">Admin kulcs (ADMIN_SECRET):</label>
        <input id="admin_key" name="admin_key" type="password" required />
      </div>

      <div class="field">
        <label id="lbl-mod-id" for="mod_id">Mod azonosító (pl. beamng_gtr):</label>
        <input id="mod_id" name="mod_id" type="text" required />
      </div>

      <div class="field">
        <label id="lbl-creator" for="creator_name">Alkotó neve:</label>
        <input id="creator_name" name="creator_name" type="text" required />
      </div>

      <div class="field">
        <label id="lbl-version" for="version">Verzió:</label>
        <input id="version" name="version" type="text" value="1.0.0" />
      </div>

      <div class="field">
        <label id="lbl-tier" for="required_tier_id">Kötelező Patreon Tier ID (opcionális, ha bármelyik tier elég, hagyd üresen):</label>
        <input id="required_tier_id" name="required_tier_id" type="text" placeholder="pl. 9876543" />
      </div>

      <div class="field">
        <label id="lbl-devices" for="max_devices">Max eszközök száma (HWID limit):</label>
        <input id="max_devices" name="max_devices" type="number" min="1" value="2" />
      </div>

      <div class="field">
        <label id="lbl-file" for="mod_file">Mod fájl (.zip vagy egyéb archívum):</label>
        <input id="mod_file" name="mod_file" type="file" required />
      </div>

      <button id="ui-generate-btn" type="submit">Védett ZIP generálása</button>
      <div id="ui-status" class="status"></div>
    </form>
  </div>

  <script>
    const WEB_I18N = {
      en: {
        title: "ModSafe – Protected Mod Package Generator",
        langLabel: "Language:",
        adminKey: "Admin Key (ADMIN_SECRET):",
        modId: "Mod ID (e.g. beamng_gtr):",
        creatorName: "Creator Name:",
        version: "Version:",
        tierId: "Required Patreon Tier ID (optional, leave empty if any tier is allowed):",
        maxDevices: "Max Devices (HWID limit):",
        modFile: "Mod File (.zip or archive):",
        generateBtn: "Generate Protected ZIP",
        submitting: "Building protected package..."
      },
      hu: {
        title: "ModSafe – Védett Mod Csomag Generáló",
        langLabel: "Nyelv:",
        adminKey: "Admin kulcs (ADMIN_SECRET):",
        modId: "Mod azonosító (pl. beamng_gtr):",
        creatorName: "Alkotó neve:",
        version: "Verzió:",
        tierId: "Kötelező Patreon Tier ID (opcionális, ha bármelyik tier elég, hagyd üresen):",
        maxDevices: "Max eszközök száma (HWID limit):",
        modFile: "Mod fájl (.zip vagy archívum):",
        generateBtn: "Védett ZIP generálása",
        submitting: "Védett csomag létrehozása..."
      },
      de: {
        title: "ModSafe – Generator für geschützte Mod-Pakete",
        langLabel: "Sprache:",
        adminKey: "Admin-Schlüssel (ADMIN_SECRET):",
        modId: "Mod-ID (z. B. beamng_gtr):",
        creatorName: "Erstellername:",
        version: "Version:",
        tierId: "Erforderliche Patreon-Tier-ID (optional, leer lassen für jedes Tier):",
        maxDevices: "Max. Geräte (HWID-Limit):",
        modFile: "Mod-Datei (.zip oder Archiv):",
        generateBtn: "Geschütztes ZIP erstellen",
        submitting: "Geschütztes Paket wird erstellt..."
      },
      es: {
        title: "ModSafe – Generador de paquetes de mods protegidos",
        langLabel: "Idioma:",
        adminKey: "Clave de administrador (ADMIN_SECRET):",
        modId: "ID del mod (ej. beamng_gtr):",
        creatorName: "Nombre del creador:",
        version: "Versión:",
        tierId: "ID de Tier de Patreon obligatorio (opcional, déjalo vacío si vale cualquiera):",
        maxDevices: "Máx. dispositivos (límite HWID):",
        modFile: "Archivo del mod (.zip o archivo):",
        generateBtn: "Generar ZIP protegido",
        submitting: "Generando paquete protegido..."
      },
      fr: {
        title: "ModSafe – Générateur de packs de mods protégés",
        langLabel: "Langue :",
        adminKey: "Clé admin (ADMIN_SECRET) :",
        modId: "ID du mod (ex. beamng_gtr) :",
        creatorName: "Nom du créateur :",
        version: "Version :",
        tierId: "ID de palier Patreon requis (optionnel, laisser vide si tout palier convient) :",
        maxDevices: "Appareils max. (limite HWID) :",
        modFile: "Fichier du mod (.zip ou archive) :",
        generateBtn: "Générer le ZIP protégé",
        submitting: "Création du pack protégé..."
      }
    };

    function applyWebLang(lang) {
      const dict = WEB_I18N[lang] || WEB_I18N.hu;
      localStorage.setItem("modsafe_web_lang", lang);
      document.documentElement.lang = lang;
      document.getElementById("ui-title").textContent = dict.title;
      document.getElementById("ui-lang-label").textContent = dict.langLabel;
      document.getElementById("lbl-admin-key").textContent = dict.adminKey;
      document.getElementById("lbl-mod-id").textContent = dict.modId;
      document.getElementById("lbl-creator").textContent = dict.creatorName;
      document.getElementById("lbl-version").textContent = dict.version;
      document.getElementById("lbl-tier").textContent = dict.tierId;
      document.getElementById("lbl-devices").textContent = dict.maxDevices;
      document.getElementById("lbl-file").textContent = dict.modFile;
      document.getElementById("ui-generate-btn").textContent = dict.generateBtn;
    }

    const selectEl = document.getElementById("langSelect");
    const savedLang = localStorage.getItem("modsafe_web_lang") || "hu";
    selectEl.value = WEB_I18N[savedLang] ? savedLang : "hu";
    applyWebLang(selectEl.value);
    selectEl.addEventListener("change", (e) => applyWebLang(e.target.value));

    document.getElementById("buildForm").addEventListener("submit", () => {
      const dict = WEB_I18N[selectEl.value] || WEB_I18N.hu;
      document.getElementById("ui-status").textContent = dict.submitting;
    });
  </script>
</body>
</html>"""
    )
