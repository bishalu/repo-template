import pytest
from pydantic import ValidationError

from repo_template.settings import load_settings


def test_missing_required_setting_fails_loudly() -> None:
    with pytest.raises(ValidationError, match="api_base_url"):
        load_settings({"APP_DATA_ROOT": "/data"})


def test_reads_prefixed_variables() -> None:
    settings = load_settings({"APP_API_BASE_URL": "https://api.example.com", "APP_DATA_ROOT": "/data", "OTHER": "x"})
    assert str(settings.api_base_url) == "https://api.example.com/"
    assert settings.log_level == "INFO"
