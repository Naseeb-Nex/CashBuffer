import hashlib

import pytest
from cryptography.fernet import Fernet

from app.core import config


def _s(monkeypatch, key):
    monkeypatch.setenv("ENCRYPTION_KEY", key)
    return config.Settings()


def test_missing_key_fails(monkeypatch):
    with pytest.raises(RuntimeError, match="not set"):
        config.validate_settings(_s(monkeypatch, ""))


def test_compromised_key_rejected(monkeypatch):
    key = Fernet.generate_key().decode()
    monkeypatch.setattr(config, "_COMPROMISED_KEY_SHA256", hashlib.sha256(key.encode()).hexdigest())
    with pytest.raises(RuntimeError, match="compromised"):
        config.validate_settings(_s(monkeypatch, key))


def test_invalid_key_rejected(monkeypatch):
    with pytest.raises(RuntimeError, match="valid Fernet"):
        config.validate_settings(_s(monkeypatch, "invalid-key"))


def test_valid_key_accepted(monkeypatch):
    config.validate_settings(_s(monkeypatch, Fernet.generate_key().decode()))
