import hashlib
import json
import os
import platform
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

import requests


APP_NAME = "MapScraper"
APP_VERSION = "0.1.0"
DEFAULT_LICENSE_VERIFY_URL = os.getenv("LICENSE_VERIFY_URL", "").strip()
LOCAL_DEV_BYPASS_KEY = os.getenv("LOCAL_DEV_BYPASS_KEY", "").strip()


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _app_data_dir() -> str:
    base = os.getenv("APPDATA") or os.path.expanduser("~")
    path = os.path.join(base, APP_NAME)
    os.makedirs(path, exist_ok=True)
    return path


def _license_cache_path() -> str:
    return os.path.join(_app_data_dir(), "license_cache.json")


def get_device_id() -> str:
    raw = "|".join(
        [
            platform.system(),
            platform.release(),
            platform.machine(),
            platform.node(),
            str(uuid.getnode()),
        ]
    )
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


@dataclass
class LicenseRecord:
    activation_key: str
    license_token: str
    verified_at: str
    expires_at: str | None = None


def load_cached_license() -> LicenseRecord | None:
    path = _license_cache_path()
    if not os.path.exists(path):
        return None
    try:
        with open(path, "r", encoding="utf-8") as f:
            payload = json.load(f)
        return LicenseRecord(
            activation_key=str(payload.get("activation_key", "")).strip(),
            license_token=str(payload.get("license_token", "")).strip(),
            verified_at=str(payload.get("verified_at", "")).strip(),
            expires_at=str(payload["expires_at"]).strip() if payload.get("expires_at") else None,
        )
    except Exception:
        return None


def save_cached_license(record: LicenseRecord) -> None:
    path = _license_cache_path()
    with open(path, "w", encoding="utf-8") as f:
        json.dump(
            {
                "activation_key": record.activation_key,
                "license_token": record.license_token,
                "verified_at": record.verified_at,
                "expires_at": record.expires_at,
            },
            f,
            ensure_ascii=False,
            indent=2,
        )


def _request_verify(activation_key: str, license_token: str | None = None, verify_url: str | None = None) -> dict[str, Any]:
    url = (verify_url or DEFAULT_LICENSE_VERIFY_URL).strip()
    if not url:
        raise RuntimeError("LICENSE_VERIFY_URL is not configured.")

    payload = {
        "app": APP_NAME,
        "version": APP_VERSION,
        "activation_key": activation_key,
        "device_id": get_device_id(),
        "license_token": license_token or "",
    }
    resp = requests.post(url, json=payload, timeout=20)
    resp.raise_for_status()
    data = resp.json()
    if not isinstance(data, dict):
        raise RuntimeError("Invalid license response payload.")
    return data


def activate_license(activation_key: str, verify_url: str | None = None) -> LicenseRecord:
    key = activation_key.strip()
    if not key:
        raise RuntimeError("Activation key is required.")

    if LOCAL_DEV_BYPASS_KEY and key == LOCAL_DEV_BYPASS_KEY:
        record = LicenseRecord(
            activation_key=key,
            license_token="dev_bypass_token",
            verified_at=_utc_now_iso(),
            expires_at=None,
        )
        save_cached_license(record)
        return record

    data = _request_verify(activation_key=key, license_token=None, verify_url=verify_url)
    if not data.get("ok"):
        raise RuntimeError(str(data.get("error") or "Activation failed."))

    record = LicenseRecord(
        activation_key=key,
        license_token=str(data.get("license_token", "")).strip(),
        verified_at=_utc_now_iso(),
        expires_at=str(data["expires_at"]).strip() if data.get("expires_at") else None,
    )
    if not record.license_token:
        raise RuntimeError("License server did not return a license_token.")
    save_cached_license(record)
    return record


def validate_cached_license(verify_url: str | None = None) -> bool:
    record = load_cached_license()
    if not record:
        return False
    # First-time activation only:
    # if local cache exists, allow app startup without online re-validation.
    return bool(record.activation_key and record.license_token)
