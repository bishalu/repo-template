"""app: composition root. Wires settings, adapters and core; nothing imports app. Run: uv run python -m repo_template.app.main"""

import logging
import sys

import httpx

from repo_template.adapters.profiles import fetch_profile
from repo_template.core.greeting import greeting
from repo_template.settings import load_settings

log = logging.getLogger(__name__)


def main(argv: list[str]) -> None:
    settings = load_settings()
    logging.basicConfig(level=settings.log_level)
    with httpx.Client(base_url=str(settings.api_base_url)) as client:
        log.info(greeting(fetch_profile(client, argv[1] if len(argv) > 1 else "me")))


if __name__ == "__main__":
    main(sys.argv)
