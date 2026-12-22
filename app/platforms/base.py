"""Small contract shared by independently implemented social connectors."""

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class PublishResult:
    """A confirmed remote publication returned by a platform API."""

    remote_post_id: str
    permalink: str | None = None


class PlatformConnector(Protocol):
    platform: str

    def publish(self, *, account: dict, content: str, idempotency_key: str) -> PublishResult:
        """Publish content and return only after the platform confirms it."""


_connectors: dict[str, PlatformConnector] = {}


def register_connector(connector: PlatformConnector) -> None:
    if not connector.platform or connector.platform in _connectors:
        raise ValueError("Connector platform must be unique and non-empty.")
    _connectors[connector.platform] = connector


def get_connector(platform: str) -> PlatformConnector:
    try:
        return _connectors[platform]
    except KeyError as error:
        raise LookupError(f"No enabled connector for platform: {platform}") from error


def registered_platforms() -> set[str]:
    """Return only connectors actually registered by the running process."""
    return set(_connectors)


def clear_connectors() -> None:
    """Clear registrations for isolated tests and worker startup."""
    _connectors.clear()
