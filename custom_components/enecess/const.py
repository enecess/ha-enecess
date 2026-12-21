"""Configuration keys, supported products, and discovery defaults."""

from dataclasses import dataclass

from .ecomain import const as ecomain

DOMAIN = "enecess"

CONST_DEVICE_TYPE = "device_type"

# device types
CONST_DEVICE_ECOMAIN = "ecomain"
CONST_DEVICE_ECOPLUG = "ecoplug"

# local config
CONST_MDNS_NAME = "mdns_name"
CONST_MDNS_IP = "mdns_ip"
CONST_LOCAL_UPDATE_INTERVAL = "local_update_interval"

# cloud config
CONST_CLOUD_HEADER_TOKEN = "Access-Token"
CONST_CLOUD_USERNAME = "username"
CONST_CLOUD_PASSWORD = "password"
CONST_CLOUD_TOKEN = "token"

CONF_CLOUD_BASE_URL = "https://hems.enecess.com"

# add mode
CONST_ADD_MODE = "mode"
CONST_ADD_MODE_LOCAL = "local"
CONST_ADD_MODE_LOCAL_AUTO = "auto"
CONST_ADD_MODE_LOCAL_MANUAL = "manual"
CONST_ADD_MODE_CLOUD = "cloud"

# ecoPlug config
CONST_ECOPLUG_SELECTED = "ecoplug_selected"
CONST_ECOPLUG_DEVICES = "ecoplug_devices"

# Modbus transport defaults
CONF_ECOMAIN_PORT = 502
CONF_ECOMAIN_UNIT_ID = 255

# time intervals
CONF_LOCAL_MDNS_SCAN_INTERVAL = 3
CONF_LOCAL_UPDATE_INTERVAL = 5
CONF_LOCAL_UPDATE_INTERVAL_CHOICES = (1, 5, 10, 30, 60)
CONF_CLOUD_UPDATE_INTERVAL = 60
CONF_LOCAL_REQUEST_TIMEOUT = 2
CONF_LOCAL_REQUEST_RETRIES = 1
CONF_LOCAL_RECONNECT_DELAY = 1
CONF_LOCAL_RECONNECT_DELAY_MAX = 5
CONF_LOCAL_UPDATE_TIMEOUT = 10
CONF_CLOUD_RETRY_DELAY = 1
CONF_CLOUD_UPDATE_TIMEOUT = 45

# Default frontend display precision for numeric sensor entities.
CONF_SENSOR_DISPLAY_PRECISION = 3


@dataclass(frozen=True)
class DiscoveryConfig:
    """Describe the mDNS service and serial prefix used for discovery."""

    mdns_type: str
    mdns_prefix: str


@dataclass(frozen=True)
class DeviceType:
    """Describe discovery support for an enecess product."""

    discovery: DiscoveryConfig | None


@dataclass(frozen=True)
class EcoMainDeviceTyp(DeviceType):
    """Describe the ecoMain product and its supported slave indexes."""

    available_slaves: list[str] | None


DEVICE_CONFIGS: dict[str, DeviceType] = {
    CONST_DEVICE_ECOMAIN: EcoMainDeviceTyp(
        available_slaves=ecomain.CONF_ECOMAIN_AVAILABLE_SLAVES,
        discovery=DiscoveryConfig(
            mdns_type=ecomain.CONF_ECOMAIN_MDNS_TYPE,
            mdns_prefix=ecomain.CONF_ECOMAIN_MDNS_PREFIX,
        ),
    ),
    CONST_DEVICE_ECOPLUG: DeviceType(discovery=None),
}
