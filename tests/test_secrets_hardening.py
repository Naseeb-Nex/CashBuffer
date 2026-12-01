import pytest
import os
from app.core import config

def test_missing_encryption_key():
    os.environ["ENCRYPTION_KEY"] = ""
    s = config.Settings()
    with pytest.raises(ValueError, match="ENCRYPTION_KEY must be set."):
        config.validate_settings(s)

def test_compromised_encryption_key():
    os.environ["ENCRYPTION_KEY"] = "REMOVED_KEY"
    s = config.Settings()
    with pytest.raises(ValueError, match="CRITICAL: Default compromised ENCRYPTION_KEY detected"):
        config.validate_settings(s)

def test_invalid_encryption_key():
    os.environ["ENCRYPTION_KEY"] = "invalid-key"
    s = config.Settings()
    with pytest.raises(ValueError, match="ENCRYPTION_KEY must be a valid Fernet key."):
        config.validate_settings(s)

def test_valid_encryption_key():
    from cryptography.fernet import Fernet
    os.environ["ENCRYPTION_KEY"] = Fernet.generate_key().decode()
    s = config.Settings()
    config.validate_settings(s)
