"""adapters: I/O at the edge. External data is validated here, so core only sees typed values."""

import httpx

from repo_template.core.greeting import Profile


def fetch_profile(client: httpx.Client, profile_id: str) -> Profile:
    response = client.get(f"/profiles/{profile_id}")
    response.raise_for_status()
    return Profile.model_validate(response.json())
