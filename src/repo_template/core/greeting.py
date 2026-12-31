"""core: pure logic. It imports no I/O, settings or outer layers (docs/architecture.md)."""

from pydantic import BaseModel, Field


class Profile(BaseModel):
    name: str = Field(min_length=1)
    visits: int = Field(ge=0)


def greeting(profile: Profile) -> str:
    if profile.visits == 0:
        return f"Welcome, {profile.name}."
    return f"Welcome back, {profile.name} (visit {profile.visits + 1})."
