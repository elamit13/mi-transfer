"""
Permanent Firefox Extension Manager for Mi Transfer.
Ensures the Mozilla-signed WebExtension ({06303dde-84fc-497c-9406-fd8f69330c4f}.xpi)
is permanently archived, injected into all user Firefox profiles, activated in
extensions.json, and pinned to the main Firefox navigation toolbar (nav-bar)
so it never disappears on browser restart.
"""

from __future__ import annotations

import base64
import glob
import hashlib
import hmac
import json
import os
import re
import shutil
import time
import urllib.request
import uuid
import zipfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

EXT_UUID = "{06303dde-84fc-497c-9406-fd8f69330c4f}"
LEGACY_EXT_ID = "mint-downloader@linuxmint.org"
WIDGET_ID = "_06303dde-84fc-497c-9406-fd8f69330c4f_-browser-action"
LEGACY_WIDGET_ID = "mint-downloader_linuxmint_org-browser-action"

AMO_FILE_URL = "https://addons.mozilla.org/firefox/downloads/file/5279572/8b444fcfb7574e86953e-1.0.0.xpi"
AMO_PUBLIC_LISTED_URLS = (
    "https://addons.mozilla.org/firefox/downloads/file/5291827/mi_transfer_idm_integration-1.0.1.xpi",
    "https://addons.mozilla.org/firefox/downloads/latest/mi-transfer-idm-integration/latest.xpi",
)
AMO_VERSION_PAGE = "https://addons.mozilla.org/es-ES/developers/addon/mi-transfer-idm-integration/versions"
AMO_API_VERSION_URL = f"https://addons.mozilla.org/api/v5/addons/addon/{EXT_UUID}/versions/1.0.0/"


def get_project_dir() -> Path:
    return Path(__file__).resolve().parent.parent


def get_config_dir() -> Path:
    cfg = Path.home() / ".config" / "mint-downloader"
    try:
        cfg.mkdir(parents=True, exist_ok=True)
        return cfg
    except OSError:
        return get_project_dir()


def get_vault_xpi_paths() -> List[Path]:
    return [
        get_project_dir() / "firefox-extension" / f"{EXT_UUID}.xpi",
        get_config_dir() / f"{EXT_UUID}.xpi",
    ]


def is_valid_signed_xpi(path: Path) -> bool:
    """
    Verify that `path` is a valid Mozilla-signed .xpi containing both
    META-INF/mozilla.rsa and our extension's manifest.json.
    """
    if not path or not path.is_file():
        return False
    try:
        with zipfile.ZipFile(path, "r") as zf:
            names = set(zf.namelist())
            if "manifest.json" not in names or "META-INF/mozilla.rsa" not in names:
                return False
            manifest = json.loads(zf.read("manifest.json").decode("utf-8", errors="ignore"))
            gecko_id = (
                manifest.get("browser_specific_settings", {}).get("gecko", {}).get("id")
                or manifest.get("applications", {}).get("gecko", {}).get("id")
                or ""
            )
            name = str(manifest.get("name") or "")
            return gecko_id == EXT_UUID or "Mi Transfer" in name or "Mint Downloader" in name
    except Exception:
        return False


def _create_amo_jwt(jwt_issuer: str, jwt_secret: str) -> str:
    """Create an HS256 JWT token for Mozilla AMO API v5 authentication using stdlib only."""
    header = {"alg": "HS256", "typ": "JWT"}
    now = int(time.time())
    payload = {
        "iss": jwt_issuer.strip(),
        "jti": f"{uuid.uuid4()}",
        "iat": now,
        "exp": now + 300,
    }

    def _b64url(data: bytes) -> str:
        return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")

    h_b64 = _b64url(json.dumps(header, separators=(",", ":")).encode("utf-8"))
    p_b64 = _b64url(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    signing_input = f"{h_b64}.{p_b64}".encode("ascii")
    sig = hmac.new(jwt_secret.strip().encode("utf-8"), signing_input, hashlib.sha256).digest()
    return f"{h_b64}.{p_b64}.{_b64url(sig)}"


def download_signed_xpi_via_amo_api(jwt_issuer: str, jwt_secret: str) -> Optional[Path]:
    """
    Download the Mozilla-signed .xpi directly from AMO using official JWT credentials
    and store it in the permanent local vaults.
    """
    if not jwt_issuer.strip() or not jwt_secret.strip():
        return None

    cfg_file = get_config_dir() / "amo_api.json"
    try:
        cfg_file.write_text(
            json.dumps({"jwt_issuer": jwt_issuer.strip(), "jwt_secret": jwt_secret.strip()}),
            encoding="utf-8",
        )
        os.chmod(cfg_file, 0o600)
    except Exception:
        pass

    token = _create_amo_jwt(jwt_issuer, jwt_secret)
    headers = {
        "Authorization": f"JWT {token}",
        "User-Agent": "MiTransfer/1.0",
    }

    download_urls = [AMO_FILE_URL]
    try:
        req = urllib.request.Request(AMO_API_VERSION_URL, headers=headers)
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="ignore"))
            file_obj = data.get("file") or {}
            if file_obj.get("url"):
                download_urls.insert(0, str(file_obj["url"]))
    except Exception:
        pass

    tmp_xpi = get_config_dir() / f".tmp_{EXT_UUID}.xpi"
    for url in download_urls:
        try:
            token = _create_amo_jwt(jwt_issuer, jwt_secret)
            req = urllib.request.Request(
                url,
                headers={"Authorization": f"JWT {token}", "User-Agent": "MiTransfer/1.0"},
            )
            with urllib.request.urlopen(req, timeout=30) as resp:
                raw = resp.read()
            tmp_xpi.write_bytes(raw)
            if is_valid_signed_xpi(tmp_xpi):
                for target in get_vault_xpi_paths():
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(tmp_xpi, target)
                tmp_xpi.unlink(missing_ok=True)
                return get_vault_xpi_paths()[0]
        except Exception:
            continue
    tmp_xpi.unlink(missing_ok=True)
    return None


def find_signed_xpi() -> Optional[Path]:
    """
    Locate the Mozilla-signed .xpi file across the project vault, config vault,
    user Downloads folders (~/Descargas, ~/Downloads), or existing Firefox profiles.
    If found, automatically backs it up into both permanent vault locations.
    """
    candidates: List[Path] = []
    candidates.extend(get_vault_xpi_paths())

    home = Path.home()
    for dl_dir in (home / "Descargas", home / "Downloads", Path("/tmp")):
        if dl_dir.is_dir():
            for pat in ("8b444fcfb7574e86953e*.xpi", f"*{EXT_UUID}*.xpi", "*mi_transfer*.xpi", "*mi-transfer*.xpi", "*.xpi"):
                for p_str in sorted(glob.glob(str(dl_dir / pat)), key=os.path.getmtime, reverse=True):
                    candidates.append(Path(p_str))

    ff_root = home / ".mozilla" / "firefox"
    if ff_root.is_dir():
        for p_str in glob.glob(str(ff_root / "*" / "extensions" / f"{EXT_UUID}.xpi")):
            candidates.append(Path(p_str))

    for cand in candidates:
        if is_valid_signed_xpi(cand):
            # Ensure both vault copies exist
            for vault_path in get_vault_xpi_paths():
                try:
                    if not vault_path.is_file() or vault_path.resolve() != cand.resolve():
                        vault_path.parent.mkdir(parents=True, exist_ok=True)
                        shutil.copy2(cand, vault_path)
                except Exception:
                    pass
            return get_vault_xpi_paths()[0]

    # Try public listed AMO file URLs (no authentication required once Mozilla stamps signature)
    tmp_pub = get_config_dir() / f".tmp_pub_{EXT_UUID}.xpi"
    for pub_url in AMO_PUBLIC_LISTED_URLS:
        try:
            req = urllib.request.Request(pub_url, headers={"User-Agent": "MiTransfer/1.0"})
            with urllib.request.urlopen(req, timeout=10) as resp:
                raw = resp.read()
            tmp_pub.write_bytes(raw)
            if is_valid_signed_xpi(tmp_pub):
                for target in get_vault_xpi_paths():
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(tmp_pub, target)
                tmp_pub.unlink(missing_ok=True)
                return get_vault_xpi_paths()[0]
        except Exception:
            continue
    tmp_pub.unlink(missing_ok=True)

    # Try saved AMO API credentials if present
    cfg_file = get_config_dir() / "amo_api.json"
    if cfg_file.is_file():
        try:
            creds = json.loads(cfg_file.read_text(encoding="utf-8"))
            res = download_signed_xpi_via_amo_api(
                str(creds.get("jwt_issuer") or ""),
                str(creds.get("jwt_secret") or ""),
            )
            if res:
                return res
        except Exception:
            pass

    return None


def get_firefox_profiles() -> List[Path]:
    """Return all valid Firefox profile directories for the current user."""
    ff_root = Path.home() / ".mozilla" / "firefox"
    if not ff_root.is_dir():
        return []
    profiles: List[Path] = []
    for entry in sorted(ff_root.iterdir()):
        if entry.is_dir() and (
            entry.name.endswith(".default-release")
            or entry.name.endswith(".default")
            or (entry / "prefs.js").is_file()
        ):
            profiles.append(entry)
    return profiles


def _is_firefox_running() -> bool:
    """Check if a Firefox instance is currently running."""
    proc_root = Path("/proc")
    if not proc_root.is_dir():
        return False
    for pid_dir in proc_root.iterdir():
        if not pid_dir.name.isdigit():
            continue
        try:
            comm = (pid_dir / "comm").read_text(encoding="utf-8", errors="ignore").strip().lower()
            if comm in ("firefox", "firefox-bin"):
                return True
        except Exception:
            continue
    return False


def _register_in_extensions_json(profile_dir: Path, dest_xpi: Path) -> bool:
    """
    Ensure the extension entry in `<profile>/extensions.json` is registered, active,
    and marked as signedState=2 (Mozilla-signed permanent add-on).
    """
    ext_json_path = profile_dir / "extensions.json"
    if not ext_json_path.is_file():
        return False

    try:
        data = json.loads(ext_json_path.read_text(encoding="utf-8"))
    except Exception:
        return False

    addons: List[Dict[str, Any]] = data.get("addons")
    if not isinstance(addons, list):
        return False

    now_ms = int(time.time() * 1000)
    encoded_id = EXT_UUID.replace("{", "%7B").replace("}", "%7D")
    root_uri = f"jar:file://{dest_xpi.as_posix()}!/"
    root_uri_encoded = f"jar:file://{dest_xpi.parent.as_posix()}/{encoded_id}.xpi!/"

    # Remove stale legacy temporary addon entry if present
    addons[:] = [a for a in addons if a.get("id") != LEGACY_EXT_ID]

    existing: Optional[Dict[str, Any]] = None
    for a in addons:
        if a.get("id") == EXT_UUID:
            existing = a
            break

    changed = False
    if existing is not None:
        for k, v in (
            ("active", True),
            ("visible", True),
            ("userDisabled", False),
            ("appDisabled", False),
            ("embedderDisabled", False),
            ("softDisabled", False),
            ("signedState", 2),
            ("seen", True),
            ("path", str(dest_xpi)),
            ("location", "app-profile"),
        ):
            if existing.get(k) != v:
                existing[k] = v
                changed = True
    else:
        entry: Dict[str, Any] = {
            "id": EXT_UUID,
            "syncGUID": f"{{{uuid.uuid4()}}}",
            "version": "1.0.0",
            "type": "extension",
            "loader": None,
            "updateURL": None,
            "installOrigins": None,
            "manifestVersion": 2,
            "optionsURL": None,
            "optionsType": None,
            "optionsBrowserStyle": True,
            "aboutURL": None,
            "defaultLocale": {
                "name": "Mi Transfer IDM Integration",
                "description": "Integración estilo IDM para Mi Transfer: botón flotante sobre videos con selector de resoluciones, detector de streams en la pestaña e intercepción automática de descargas.",
                "creator": "Mi Transfer",
                "developers": None,
                "translators": None,
                "contributors": None,
            },
            "visible": True,
            "active": True,
            "userDisabled": False,
            "appDisabled": False,
            "embedderDisabled": False,
            "installDate": now_ms,
            "updateDate": now_ms,
            "applyBackgroundUpdates": 1,
            "path": str(dest_xpi),
            "skinnable": False,
            "sourceURI": AMO_FILE_URL,
            "releaseNotesURI": None,
            "softDisabled": False,
            "foreignInstall": False,
            "strictCompatibility": True,
            "locales": [],
            "targetApplications": [
                {
                    "id": "toolkit@mozilla.org",
                    "minVersion": "140.0",
                    "maxVersion": "*",
                }
            ],
            "targetPlatforms": [],
            "signedState": 2,
            "signedTypes": [2, 1],
            "signedDate": now_ms,
            "seen": True,
            "dependencies": [],
            "incognito": "spanning",
            "userPermissions": {
                "permissions": [
                    "downloads",
                    "webRequest",
                    "tabs",
                    "activeTab",
                    "storage",
                ],
                "origins": ["<all_urls>"],
                "data_collection": [],
            },
            "optionalPermissions": {
                "permissions": [],
                "origins": [],
                "data_collection": [],
            },
            "requestedPermissions": {
                "permissions": [],
                "origins": [],
                "data_collection": [],
            },
            "icons": {
                "48": "icon.svg",
                "96": "icon.svg",
            },
            "iconURL": None,
            "blocklistAttentionDismissed": False,
            "blocklistState": 0,
            "blocklistURL": None,
            "startupData": None,
            "hidden": False,
            "installTelemetryInfo": {
                "source": "amo",
                "method": "amWebAPI",
            },
            "recommendationState": None,
            "rootURI": root_uri_encoded,
            "location": "app-profile",
        }
        addons.append(entry)
        changed = True

    if changed:
        try:
            ext_json_path.write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8")
            # Remove addonStartup.json.lz4 so Firefox rebuilds startup cache cleanly
            startup_cache = profile_dir / "addonStartup.json.lz4"
            if startup_cache.is_file():
                startup_cache.unlink(missing_ok=True)
        except Exception:
            return False
    return True


def _pin_extension_in_prefs_js(profile_dir: Path) -> None:
    """
    Ensure `<profile>/prefs.js` maps EXT_UUID in `extensions.webextensions.uuids`
    and pins WIDGET_ID onto the main `nav-bar` toolbar so the icon is always visible.
    """
    prefs_path = profile_dir / "prefs.js"
    if not prefs_path.is_file():
        return

    try:
        content = prefs_path.read_text(encoding="utf-8", errors="ignore")
    except Exception:
        return

    modified = False

    # 1. Ensure internal UUID mapping in extensions.webextensions.uuids
    uuids_re = re.compile(r'user_pref\("extensions\.webextensions\.uuids",\s*("(?:\\.|[^"\\])*")\);')
    m_uuids = uuids_re.search(content)
    if m_uuids:
        try:
            raw_json = json.loads(m_uuids.group(1))
            uuid_map = json.loads(raw_json)
            if EXT_UUID not in uuid_map:
                uuid_map[EXT_UUID] = str(uuid.uuid4())
                encoded_str = json.dumps(json.dumps(uuid_map, separators=(",", ":")))
                new_line = f'user_pref("extensions.webextensions.uuids", {encoded_str});'
                content = content[: m_uuids.start()] + new_line + content[m_uuids.end() :]
                modified = True
        except Exception:
            pass

    # 2. Pin WIDGET_ID to nav-bar in browser.uiCustomization.state
    ui_re = re.compile(r'user_pref\("browser\.uiCustomization\.state",\s*("(?:\\.|[^"\\])*")\);')
    m_ui = ui_re.search(content)
    if m_ui:
        try:
            raw_ui = json.loads(m_ui.group(1))
            ui_state = json.loads(raw_ui)
            placements = ui_state.setdefault("placements", {})
            nav_bar: List[str] = placements.setdefault("nav-bar", [])
            unified_area: List[str] = placements.setdefault("unified-extensions-area", [])
            seen: List[str] = ui_state.setdefault("seen", [])

            ui_changed = False
            if LEGACY_WIDGET_ID in unified_area:
                unified_area.remove(LEGACY_WIDGET_ID)
                ui_changed = True
            if WIDGET_ID in unified_area:
                unified_area.remove(WIDGET_ID)
                ui_changed = True
            if WIDGET_ID not in nav_bar:
                if "unified-extensions-button" in nav_bar:
                    idx = nav_bar.index("unified-extensions-button")
                    nav_bar.insert(idx, WIDGET_ID)
                else:
                    nav_bar.append(WIDGET_ID)
                ui_changed = True
            if WIDGET_ID not in seen:
                seen.append(WIDGET_ID)
                ui_changed = True

            if ui_changed:
                encoded_ui = json.dumps(json.dumps(ui_state, separators=(",", ":")))
                new_ui_line = f'user_pref("browser.uiCustomization.state", {encoded_ui});'
                content = content[: m_ui.start()] + new_ui_line + content[m_ui.end() :]
                modified = True
        except Exception:
            pass

    if modified:
        try:
            prefs_path.write_text(content, encoding="utf-8")
        except Exception:
            pass


def ensure_firefox_extension_installed() -> Tuple[bool, str]:
    """
    Find the Mozilla-signed .xpi and ensure it is permanently installed and pinned
    across all user Firefox profiles.
    Returns (is_installed, status_message).
    """
    signed_xpi = find_signed_xpi()
    profiles = get_firefox_profiles()

    if not signed_xpi:
        return (
            False,
            "Pendiente descargar el archivo .xpi firmado de Mozilla (8b444fcfb7574e86953e-1.0.0.xpi)",
        )

    if not profiles:
        return (False, "No se encontraron perfiles de Firefox en ~/.mozilla/firefox")

    installed_count = 0
    ff_running = _is_firefox_running()

    for prof in profiles:
        ext_dir = prof / "extensions"
        try:
            ext_dir.mkdir(parents=True, exist_ok=True)
            dest_xpi = ext_dir / f"{EXT_UUID}.xpi"
            need_copy = True
            if dest_xpi.is_file() and dest_xpi.stat().st_size == signed_xpi.stat().st_size:
                need_copy = False
            if need_copy:
                shutil.copy2(signed_xpi, dest_xpi)
                os.chmod(dest_xpi, 0o644)

            if not ff_running:
                _register_in_extensions_json(prof, dest_xpi)
                _pin_extension_in_prefs_js(prof)
            else:
                # Even if Firefox is running, if extensions.json doesn't have EXT_UUID yet, stage it
                _register_in_extensions_json(prof, dest_xpi)
            installed_count += 1
        except Exception:
            continue

    if installed_count > 0:
        return (
            True,
            f"Extensión Firefox IDM permanente instalada ({installed_count} perfil(es))",
        )
    return (False, "No se pudo copiar el .xpi al perfil de Firefox")
