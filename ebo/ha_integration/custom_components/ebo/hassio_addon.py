"""Thin async client for the Supervisor API — used to locate the EBO add-on and read the
data-API endpoint (internal hostname + token) so the integration can reach it, all without MQTT.

Uses Home Assistant's official Supervisor client (aiohasupervisor via Unix socket) instead of
the deprecated SUPERVISOR_TOKEN-over-TCP calls.
"""

from __future__ import annotations

import logging

from aiohasupervisor.exceptions import SupervisorError

from homeassistant.components.hassio import get_supervisor_client
from homeassistant.core import HomeAssistant

from .const import ADDON_SLUG_SUFFIX, API_PORT, CONF_API_TOKEN

_LOGGER = logging.getLogger(__name__)


class AddonError(Exception):
    """A Supervisor API call failed (or the add-on isn't installed)."""


async def async_find_slug(hass: HomeAssistant) -> str | None:
    """Return the slug of the installed EBO add-on, or None if it isn't installed."""
    client = get_supervisor_client(hass)
    try:
        addons = await client.addons.list()
    except SupervisorError as err:
        raise AddonError(f"Supervisor addons.list failed: {err}") from err
    for addon in addons:
        if addon.slug.endswith(ADDON_SLUG_SUFFIX):
            return addon.slug
    return None


async def async_get_endpoint(hass: HomeAssistant) -> tuple[str, str] | None:
    """Find the add-on and return (api_base_url, token), or None if unavailable.

    The API base uses the add-on's internal Supervisor hostname (reachable from HA core regardless
    of LAN/VLAN firewalls); the token is the add-on option persisted by the add-on on first run.
    """
    slug = await async_find_slug(hass)
    if not slug:
        return None
    client = get_supervisor_client(hass)
    try:
        info = await client.addons.addon_info(slug)
    except SupervisorError as err:
        raise AddonError(f"Supervisor addon_info({slug}) failed: {err}") from err
    host = info.hostname
    token = (info.options or {}).get(CONF_API_TOKEN)
    if not host or not token:
        return None
    return (f"http://{host}:{API_PORT}", token)
