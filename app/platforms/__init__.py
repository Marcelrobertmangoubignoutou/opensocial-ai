"""Platform connector contracts and registry."""

from app.platforms.base import PlatformConnector, PublishResult, clear_connectors, get_connector, register_connector

__all__ = ["PlatformConnector", "PublishResult", "clear_connectors", "get_connector", "register_connector"]
