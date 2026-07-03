"""Loads and validates configuration from environment variables / .env file."""
from __future__ import annotations

import os
import re
from dataclasses import dataclass

import keyring
from dotenv import load_dotenv

load_dotenv()

# Service name used to store/read the password in the OS credential store
# (Windows Credential Manager, macOS Keychain, etc.).
KEYRING_SERVICE = "naukri-updater"


class ConfigError(Exception):
    """Raised when configuration is missing or invalid."""


@dataclass(frozen=True)
class Config:
    email: str
    password: str
    run_time: str
    resume_path: str
    mobile_number: str
    headless: bool

    @staticmethod
    def load() -> "Config":
        email = os.getenv("NAUKRI_EMAIL", "").strip()
        password = os.getenv("NAUKRI_PASSWORD", "").strip()
        run_time = os.getenv("RUN_TIME", "").strip()
        resume_path = os.getenv("RESUME_PATH", "").strip()
        mobile_number = os.getenv("MOBILE_NUMBER", "").strip()
        headless = os.getenv("HEADLESS", "true").strip().lower() in {"1", "true", "yes", "y"}

        # Prefer the OS credential store over a plaintext password in .env.
        if not password and email:
            password = (keyring.get_password(KEYRING_SERVICE, email) or "").strip()

        errors: list[str] = []

        if not email:
            errors.append("NAUKRI_EMAIL is required.")
        if not password:
            errors.append(
                "Password not found. Either set NAUKRI_PASSWORD in .env, or store it "
                "securely with:  python main.py --set-password"
            )

        if not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", run_time):
            errors.append("RUN_TIME must be in 24h HH:MM format (e.g. 10:30).")

        if not resume_path:
            errors.append("RESUME_PATH is required.")
        elif not os.path.isfile(resume_path):
            errors.append(f"RESUME_PATH does not point to an existing file: {resume_path}")

        # MOBILE_NUMBER is optional and unused by the current freshness flow
        # (Naukri gates mobile changes behind OTP). Validate only if provided.
        if mobile_number and not re.fullmatch(r"\d{10}", mobile_number):
            errors.append("MOBILE_NUMBER, if set, must be exactly 10 digits (no country code).")

        if errors:
            raise ConfigError("Invalid configuration:\n  - " + "\n  - ".join(errors))

        return Config(
            email=email,
            password=password,
            run_time=run_time,
            resume_path=resume_path,
            mobile_number=mobile_number,
            headless=headless,
        )
