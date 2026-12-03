"""The only module that reads the environment. A missing required value fails at startup, not mid-run."""

import os
from collections.abc import Mapping
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, HttpUrl

PREFIX = "APP_"


class Settings(BaseModel, frozen=True):
    api_base_url: HttpUrl
    data_root: Path
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"


def load_settings(environ: Mapping[str, str] = os.environ) -> Settings:
    """Read APP_* variables (APP_API_BASE_URL -> api_base_url) and validate them."""
    fields = {key.removeprefix(PREFIX).lower(): value for key, value in environ.items() if key.startswith(PREFIX)}
    return Settings.model_validate(fields)
