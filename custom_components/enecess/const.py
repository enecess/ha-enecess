"""Configuration keys, supported products, and discovery defaults."""

from dataclasses import dataclass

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

# ecoMain config
CONST_ECOMAIN_HOST = "ecomain_host"
CONST_ECOMAIN_PORT = "ecomain_port"
CONF_ECOMAIN_PORT = 502

CONST_ECOMAIN_SERIAL = "ecomain_serial"
CONST_ECOMAIN_MASTERS = "ecomain_masters"
CONST_ECOMAIN_SELECTED_SLAVES = "ecomain_selected_slaves"
CONST_ECOMAIN_ONLINE_SLAVES = "ecomain_online_slaves"

CONF_ECOMAIN_AVAILABLE_SLAVES = ["1", "2", "3"]
CONF_ECOMAIN_MDNS_PREFIX = "enecess-main-"
CONF_ECOMAIN_MDNS_TYPE = "_http._tcp.local."
CONF_ECOMAIN_UNIT_ID = 255
CONF_ECOMAIN_MIN_FIRMWARE_VERSION = 136
CONF_ECOMAIN_PHASE_FIRMWARE_VERSION = 139
CONF_ECOMAIN_EXTENDED_FIRMWARE_VERSION = 139
CONF_ECOMAIN_SOLAR_FIRMWARE_VERSION = 140
CONF_ECOMAIN_SOLAR_DEVICE_INDEX = 4
CONF_ECOMAIN_SOLAR_CAPACITY_MAX = 4294967295
CONST_ECOMAIN_FIRMWARE_VERSION = "ecomain_firmware_version"
CONF_ECOMAIN_FIRMWARE_VERSION_REGISTER = 3009
CONF_ECOMAIN_FIRMWARE_READ_TIMEOUT = 5
CONF_ECOMAIN_SLAVE_ONLINE_REGISTER_START = 3101
CONF_ECOMAIN_SLAVE_ONLINE_REGISTER_COUNT = 3

CONST_ECOMAIN_CLOUD_MASTER_ID = "ecomain_cloud_master_id"
CONST_ECOMAIN_CLOUD_MASTER = "ecomain_cloud_master"
CONST_ECOMAIN_CLOUD_SLAVES = "ecomain_cloud_slaves"
CONST_ECOMAIN_CLOUD_SLAVE_MAP = "ecomain_cloud_slave_map"

# Extra derived entity config
CONST_EXTRA_ENTITIES = "extra_entities"
CONST_MEASUREMENT_TYPES = "measurement_types"
CONST_SOLAR_MEASUREMENT_TYPES = "solar_measurement_types"
CONST_EXTRA_ACTION = "extra_action"
CONST_EXTRA_ACTION_FINISH = "finish"
CONST_EXTRA_ACTION_ADD_TRANSFORM = "add_transform"
CONST_EXTRA_ACTION_ADD_AGGREGATE = "add_aggregate"
CONST_EXTRA_ACTION_REMOVE = "remove"
CONST_EXTRA_ENTITY_NAME = "extra_entity_name"
CONST_EXTRA_ENTITY_OPERATION = "extra_entity_operation"
CONST_EXTRA_ENTITY_SOURCE = "extra_entity_source"
CONST_EXTRA_ENTITY_SOURCES = "extra_entity_sources"
CONST_EXTRA_ENTITY_SOURCE_KIND = "extra_entity_source_kind"
CONST_EXTRA_ENTITY_REMOVE = "extra_entity_remove"
CONST_EXTRA_OPERATION_INVERT = "invert"
CONST_EXTRA_OPERATION_ABSOLUTE = "absolute"
CONST_EXTRA_OPERATION_SUM = "sum"
CONST_EXTRA_OPERATION_AVERAGE = "average"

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
        available_slaves=CONF_ECOMAIN_AVAILABLE_SLAVES,
        discovery=DiscoveryConfig(
            mdns_type=CONF_ECOMAIN_MDNS_TYPE,
            mdns_prefix=CONF_ECOMAIN_MDNS_PREFIX,
        ),
    ),
    CONST_DEVICE_ECOPLUG: DeviceType(discovery=None),
}
