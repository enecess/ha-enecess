"""Small HA boundary doubles for offline config-flow behavior tests."""

from contextvars import ContextVar
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta, timezone
import importlib
import json
from pathlib import Path
import sys
import types
from unittest.mock import AsyncMock, patch

import voluptuous as vol

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / '.superpowers/test-deps'))


def submit_values(result, values):
    """Select navigation from the action field actually displayed by the form."""
    values = dict(values)
    fields = {str(key) for key in result['data_schema'].schema}
    if 'flow_action' in values and 'flow_action' not in fields and 'extra_action' in fields:
        values['extra_action'] = values.pop('flow_action')
    return result['data_schema'](values)


async def select_formula_sources(flow, values):
    """Follow both displayed pages when a test needs an expression-ready draft."""
    result = await flow.async_step_extra_formula()
    result = await flow.async_step_extra_formula(submit_values(result, {
        key: value for key, value in values.items() if key != 'extra_entity_sources'
    }))
    if result.get('errors'):
        return result
    assert result['step_id'] == 'extra_formula_sources'
    return await flow.async_step_extra_formula_sources(submit_values(
        result, formula_source_values(result, values['extra_entity_sources'])
    ))


def formula_source_values(result, sources):
    """Map test source keys into groups offered by the displayed form."""
    grouped = {}
    found = set()
    for key, control in result['data_schema'].schema.items():
        if not str(key).startswith('extra_formula_sources_'):
            continue
        offered = {item['value'] for item in control.config['options']}
        grouped[str(key)] = [source for source in sources if source in offered]
        found.update(grouped[str(key)])
    assert found == set(sources), f'Sources not offered by form: {set(sources) - found}'
    return grouped


def load_flow(test):
    """Load the registered setup class and its options factory with HA doubles."""
    saved = patch.dict(sys.modules)
    saved.start()
    test.addCleanup(saved.stop)
    for name in tuple(sys.modules):
        if name.startswith(('homeassistant', 'custom_components.enecess', 'aiohttp')):
            sys.modules.pop(name)

    def module(name, path=None, **attributes):
        item = types.ModuleType(name)
        if path is not None:
            item.__path__ = [str(path)]
        item.__dict__.update(attributes)
        sys.modules[name] = item
        return item

    module('custom_components', ROOT / 'custom_components')
    module('custom_components.enecess', ROOT / 'custom_components/enecess')
    module('homeassistant', ROOT)
    module('homeassistant.components', ROOT)
    module('homeassistant.helpers', ROOT)
    module('homeassistant.helpers.http', current_request=ContextVar("current_request", default=None))
    module('homeassistant.helpers.service_info', ROOT)

    class Flow:
        def __new__(cls, *args, **kwargs):
            flow = super().__new__(cls)
            flow.context = {"language": "en"}
            flow.hass = types.SimpleNamespace(config=types.SimpleNamespace(language="en"))
            return flow

        def __init_subclass__(cls, **kwargs):
            pass

        def async_show_form(self, **kwargs):
            return {'type': 'form', **kwargs}

        def async_create_entry(self, **kwargs):
            return {'type': 'create_entry', **kwargs}

        def async_abort(self, **kwargs):
            return {'type': 'abort', **kwargs}

        def _async_current_entries(self):
            return []

        async def async_set_unique_id(self, unique_id, **kwargs):
            self.context['unique_id'] = unique_id
            return None

        def _abort_if_unique_id_configured(self, **kwargs):
            # Discovery de-duplication is tested against the real HA flow manager.
            pass

        def _set_confirm_only(self):
            self.context["confirm_only"] = True

    module('homeassistant.config_entries', ConfigFlow=Flow, OptionsFlow=Flow,
           ConfigEntry=types.SimpleNamespace)
    class Section:
        def __init__(self, schema, options=None):
            self.schema = schema
            self.options = {"collapsed": False, **(options or {})}

        def __call__(self, value):
            return self.schema(value)

    module('homeassistant.data_entry_flow', FlowResult=dict, section=Section)
    module('homeassistant.core', HomeAssistant=object, callback=lambda f: f)
    module('homeassistant.components.zeroconf')
    module('homeassistant.helpers.service_info.zeroconf', ZeroconfServiceInfo=object)
    module('homeassistant.helpers.device_registry', DeviceInfo=dict)
    module('homeassistant.helpers.entity_registry')
    module('homeassistant.helpers.aiohttp_client', async_get_clientsession=lambda h: None)

    async def translated(hass, language, category, integrations):
        (domain,) = integrations
        path = ROOT / "custom_components" / domain / "translations" / f"{language}.json"
        labels = json.loads(path.read_text(encoding="utf-8"))[category]
        return {f"component.{domain}.{category}.{key}": value for key, value in labels.items()}

    module(
        "homeassistant.helpers.translation",
        async_get_translations=AsyncMock(side_effect=translated),
    )
    local = timezone(timedelta(hours=8))
    module("homeassistant.util", dt=types.SimpleNamespace(
        now=lambda: datetime.now(local),
        utcnow=lambda: datetime.now(UTC),
        as_local=lambda stamp: stamp.astimezone(local),
        as_utc=lambda stamp: stamp.replace(tzinfo=stamp.tzinfo or local).astimezone(UTC),
    ))

    class DateTimeSelector:
        def __call__(self, value):
            if not isinstance(value, datetime):
                vol.Coerce(datetime.fromisoformat)(value)
            return value

    class Selector:
        def __init__(self, config):
            self.config = config

        def __call__(self, value):
            options = self.config.get('options')
            if options is None:
                if not isinstance(value, str):
                    raise vol.Invalid('expected text')
                return value
            allowed = [item['value'] if isinstance(item, dict) else item for item in options]
            if self.config.get('multiple'):
                if not isinstance(value, list):
                    raise vol.Invalid('expected a list')
                values = value
            else:
                values = [value]
            if any(not isinstance(item, str) or item not in allowed for item in values):
                raise vol.Invalid('not an offered choice')
            return value

    class NumberSelector:
        def __init__(self, config):
            self.config = config

        def __call__(self, value):
            value = vol.Coerce(float)(value)
            if value < self.config.get('min', float('-inf')):
                raise vol.Invalid('value too small')
            if value > self.config.get('max', float('inf')):
                raise vol.Invalid('value too large')
            return value

    module('homeassistant.helpers.selector', SelectSelector=Selector,
           DateTimeSelector=DateTimeSelector, BooleanSelector=lambda: vol.Coerce(bool),
           SelectSelectorConfig=lambda **kwargs: kwargs,
           NumberSelector=NumberSelector, NumberSelectorConfig=lambda **kwargs: kwargs,
           NumberSelectorMode=types.SimpleNamespace(BOX='box', SLIDER='slider'),
           TextSelector=Selector, TextSelectorConfig=lambda **kwargs: kwargs,
           SelectSelectorMode=types.SimpleNamespace(LIST='list', DROPDOWN='dropdown'))

    @dataclass(frozen=True, kw_only=True)
    class Description:
        key: str
        name: str | None = None
        native_unit_of_measurement: str | None = None
        device_class: str | None = None
        state_class: str | None = None
        suggested_display_precision: int | None = None
        translation_key: str | None = None

    classes = types.SimpleNamespace(**{n: n.lower() for n in (
        'POWER', 'ENERGY', 'REACTIVE_ENERGY', 'APPARENT_POWER', 'REACTIVE_POWER',
        'VOLTAGE', 'CURRENT', 'POWER_FACTOR', 'FREQUENCY', 'IRRADIANCE', 'TEMPERATURE')})
    module('homeassistant.components.sensor', SensorDeviceClass=classes,
           SensorEntityDescription=Description,
           SensorStateClass=types.SimpleNamespace(MEASUREMENT='measurement', TOTAL_INCREASING='total_increasing', TOTAL='total'))
    module('homeassistant.const', Platform=types.SimpleNamespace(SENSOR='sensor', SWITCH='switch'),
           UnitOfEnergy=types.SimpleNamespace(WATT_HOUR='Wh', KILO_WATT_HOUR='kWh'),
           UnitOfPower=types.SimpleNamespace(WATT='W', VOLT_AMPERE='VA'),
           UnitOfApparentPower=types.SimpleNamespace(VOLT_AMPERE='VA'),
           UnitOfReactivePower=types.SimpleNamespace(VOLT_AMPERE_REACTIVE='var'),
           UnitOfReactiveEnergy=types.SimpleNamespace(VOLT_AMPERE_REACTIVE_HOUR='varh'),
           UnitOfElectricPotential=types.SimpleNamespace(VOLT='V'),
           UnitOfElectricCurrent=types.SimpleNamespace(AMPERE='A'),
           UnitOfFrequency=types.SimpleNamespace(HERTZ='Hz'), PERCENTAGE='%')
    module('aiohttp', ClientSession=object, ClientResponse=object)
    return importlib.import_module('custom_components.enecess.config_flow').ConfigFlow
