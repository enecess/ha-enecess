"""Evaluate ecoMain transforms, aggregates and saved formulas."""

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from ...const import CONF_SENSOR_DISPLAY_PRECISION
from ..const import (
    CONST_EXTRA_OPERATION_ABSOLUTE,
    CONST_EXTRA_OPERATION_AVERAGE,
    CONST_EXTRA_OPERATION_INVERT,
    CONST_EXTRA_OPERATION_SUM,
)
from ..identity import device_info, sensor_unique_id
from .formula import (
    FORMULA_RESULT_TYPES,
    FormulaError,
    evaluate_formula,
    validate_formula,
)

_FORMULA_UNITS = {
    "power": "W",
    "energy": "Wh",
    "reactive_energy": "varh",
    "apparent_energy": "VAh",
    "apparent_power": "VA",
    "reactive_power": "var",
    "voltage": "V",
    "current": "A",
    "power_factor": None,
    "frequency": "Hz",
    "number": None,
}


class EcoMainExtraSensor(CoordinatorEntity, SensorEntity):
    """Derived ecoMain sensor from one or more source sensors."""

    _attr_has_entity_name = True

    entity_description: SensorEntityDescription

    def __init__(
        self,
        coordinator,
        mode: str,
        serial: str,
        extra_config: dict,
        source_description: SensorEntityDescription | None,
        device_index: int,
        *,
        via_device_id: str | None = None,
    ) -> None:
        """Build a derived sensor while preserving saved formulas and names."""
        super().__init__(coordinator)
        self._extra_config = extra_config
        self._sources = (
            list(extra_config.get("sources") or [])
            if isinstance(extra_config.get("sources"), list)
            else []
        )
        self._operation = extra_config.get("operation")
        self._formula = None
        self._variables = {}
        if self._operation == "formula":
            device_index = 0
            result_type = extra_config.get("result_type")
            valid_type = (
                isinstance(result_type, str) and result_type in FORMULA_RESULT_TYPES
            )
            variables = extra_config.get("variables")
            if (
                valid_type
                and isinstance(variables, dict)
                and variables
                and all(
                    isinstance(name, str)
                    and isinstance(source, str)
                    and source in self._sources
                    for name, source in variables.items()
                )
            ):
                try:
                    self._formula = validate_formula(
                        extra_config.get("expression"), variables
                    )
                except FormulaError:
                    pass
                else:
                    self._variables = {
                        name: variables[name]
                        for name in self._formula.referenced_variables
                    }
            source_description = SensorEntityDescription(
                key=extra_config["key"],
                native_unit_of_measurement=_FORMULA_UNITS.get(result_type)
                if valid_type
                else None,
                device_class=getattr(SensorDeviceClass, result_type.upper(), None)
                if valid_type
                else None,
                state_class=SensorStateClass.TOTAL
                if result_type in ("energy", "reactive_energy", "apparent_energy")
                else SensorStateClass.MEASUREMENT,
            )
        self.entity_description = SensorEntityDescription(
            key=extra_config["key"],
            name=extra_config.get("name") or extra_config["key"],
            native_unit_of_measurement=source_description.native_unit_of_measurement,
            device_class=source_description.device_class,
            state_class=source_description.state_class,
            suggested_display_precision=CONF_SENSOR_DISPLAY_PRECISION,
        )

        self._attr_device_info = device_info(serial, device_index, mode, via_device_id)
        self._attr_unique_id = sensor_unique_id(
            serial, device_index, extra_config["key"], mode
        )

    @property
    def available(self) -> bool:
        """Return whether all required source values can produce a result."""
        if not self.coordinator.last_update_success:
            return False
        if self._operation == "formula":
            return self.native_value is not None
        data = self.coordinator.data or {}
        return all(
            source in data and data[source] is not None for source in self._sources
        )

    @property
    def native_value(self):
        """Evaluate the saved formula or transformation over current sources."""
        data = self.coordinator.data or {}
        if self._operation == "formula":
            if self._formula is None:
                return None
            try:
                return evaluate_formula(
                    self._formula,
                    {
                        name: data.get(source)
                        for name, source in self._variables.items()
                    },
                )
            except FormulaError:
                return None
        try:
            values = [float(data[source]) for source in self._sources]
        except (KeyError, TypeError, ValueError):
            return None

        if not values:
            return None
        if self._operation == CONST_EXTRA_OPERATION_INVERT:
            return -values[0]
        if self._operation == CONST_EXTRA_OPERATION_ABSOLUTE:
            return abs(values[0])
        if self._operation == CONST_EXTRA_OPERATION_SUM:
            return sum(values)
        if self._operation == CONST_EXTRA_OPERATION_AVERAGE:
            return sum(values) / len(values)
        return None
