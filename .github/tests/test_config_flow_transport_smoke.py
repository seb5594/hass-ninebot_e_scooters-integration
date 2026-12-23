from source_helpers import parse_source
import ast, asyncio, dataclasses, functools, re, secrets, types, logging
from pathlib import Path
from custom_components.ninebot_e_scooters.helpers.discovery import (
    advertised_model, is_scooter_advertisement, needs_explicit_model)
from custom_components.ninebot_e_scooters.helpers import sensor_groups
from custom_components.ninebot_e_scooters.helpers.utilities import parse_app_key
from custom_components.ninebot_e_scooters.models.profiles import (
    AUTO_MODEL, PROFILES_BY_NAME, configured_model, needs_login_key)
src = Path(__file__).resolve().parents[2] / 'custom_components' / 'ninebot_e_scooters'
parsed=parse_source((src/'config_flow.py').read_text())
configs=[n for n in parsed.body if isinstance(n,(ast.FunctionDef,ast.ClassDef))]

class FakeConfigFlow:
    _ids = iter(f'fake-flow-{i}' for i in range(100000))
    def __init__(self): self.context={}; self.flow_id=next(FakeConfigFlow._ids)
    def __init_subclass__(cls, **kwargs): super().__init_subclass__()
    def _async_current_ids(self, include_ignore=False): return set()
    async def async_set_unique_id(self, address, *, raise_on_progress=True): self.uid=address
    def _abort_if_unique_id_configured(self): return None
    def async_show_form(self, **kwargs): return {'type':'form',**kwargs}
    def async_create_entry(self, **kwargs): return {'type':'entry',**kwargs}
    def async_abort(self, **kwargs): return {'type':'abort',**kwargs}

class FakeBT:
    def __init__(self, devices): self.devices=devices;self.scans=0
    def async_discovered_service_info(self,hass,connectable):
        return self.devices if connectable else self.devices
    async def async_request_active_scan(self,hass): self.scans+=1
    def async_ble_device_from_address(self,hass,address,connectable=True): return object()

class FakeHass:
    """hass.async_create_task is synchronous in Home Assistant: it returns the
    Task it schedules rather than being awaited itself."""
    def async_create_task(self, coro, name=None): return asyncio.ensure_future(coro)

async def fake_async_attempt_pairing(hass, ble_device, name, flow_id):
    """Stands in for runtime/flow_pairing.py: pairing always succeeds here,
    the behavior that part of the flow builds on is exercised separately in
    .github/tests/test_flow_pairing.py."""
    return types.SimpleNamespace(protocol='ble129', app_key=b'\x00' * 16, error=None)

class Vol:
    @staticmethod
    def Required(k, **kw): return k
    @staticmethod
    def Optional(k, **kw): return k
    @staticmethod
    def In(choices): return choices
    @staticmethod
    def Schema(schema): return schema
    @staticmethod
    def Coerce(kind): return kind
    @staticmethod
    def Range(**kwargs): return kwargs
    @staticmethod
    def All(*args): return args

class FakeStore:
    contents = {}
    def __init__(self, _hass, _version, key, **_kwargs): self.key=key
    async def async_load(self): return self.contents.get(self.key)

fake_bt=FakeBT([])
namespace={'__name__':'fake_flow','__builtins__':__builtins__, 'Any':object,
    'ConfigFlow':FakeConfigFlow,'OptionsFlow':object,'ConfigEntry':object,
    'ConfigFlowResult':object,'DOMAIN':'ninebot_e_scooters','CONF_ADDRESS':'address',
    'CONF_POLL_INTERVAL':'poll_interval','DEFAULT_POLL_INTERVAL':10,'MAX_POLL_INTERVAL':120,
    'CONF_MODEL':'model','AUTO_MODEL':AUTO_MODEL,'configured_model':configured_model,
    'CONF_PAIRING_PASSWORD':'pairing_password','parse_app_key':parse_app_key,
    'CONFIGURABLE_MODELS':(AUTO_MODEL,'Mi Electric Scooter 1S'),
    'MODEL':'Mi Electric Scooter 1S','REPORT_URL':'https://example.invalid/report',
    'MIN_POLL_INTERVAL':5,'bluetooth':fake_bt,'async_request_active_scan':fake_bt.async_request_active_scan,
    'vol':Vol,'secrets':secrets,
    'asyncio':asyncio,'re':re,'_LOGGER':logging.getLogger('test'),
    'callback':lambda func:func,
    'Store': FakeStore, 'storage_key': lambda addr:addr,
    'restore': lambda payload, _address: (types.SimpleNamespace(serial=payload),None) if payload else (None,None),
    'CONF_SENSOR_GROUPS': sensor_groups.CONF_SENSOR_GROUPS,
    'OPTIONAL_SENSOR_GROUPS': sensor_groups.OPTIONAL_SENSOR_GROUPS,
    'sensor_groups_option': sensor_groups.sensor_groups_option,
    'SelectSelector': lambda config: config, 'SelectSelectorConfig': dict,
    'SelectSelectorMode': types.SimpleNamespace(LIST='list', DROPDOWN='dropdown'),
    'is_scooter_advertisement': is_scooter_advertisement,
    'needs_explicit_model': needs_explicit_model,
    'advertised_model': advertised_model, 'needs_login_key': needs_login_key,
    'PROFILES_BY_NAME': PROFILES_BY_NAME, 'partial': functools.partial,
    'CONF_LOGIN_KEY': 'login_key', 'CONF_CLOUD_MODEL': 'cloud_model',
    'KeyLoginSteps': type('KeyLoginSteps', (), {}), 'KeyRequest': object,
    'identify_model': lambda serial, _name: types.SimpleNamespace(model='Mi Electric Scooter 1S' if serial.startswith('25700/') else None),
    'async_attempt_pairing': fake_async_attempt_pairing,
    'supports_progress_task': lambda flow: False,
    'async_create_flow_task': lambda hass, target, name: hass.async_create_task(target, name)}
mod=ast.Module(body=[ast.ImportFrom(module='__future__',names=[ast.alias(name='annotations')],level=0)]+configs,type_ignores=[])
exec(compile(ast.fix_missing_locations(mod), '<fake_config_flow>', 'exec'),namespace)
Flow=namespace['NinebotScooterConfigFlow']

@dataclasses.dataclass
class Info:
    address:str
    name:str
    service_uuids:list
    device:object=None

async def main():
    no=Flow();no.hass=FakeHass();no.context={};no.flow_id='fake-flow-id'
    r=await no.async_step_user()
    assert r['step_id']=='retry_scan',r
    assert fake_bt.scans==1
    r=await no.async_step_retry_scan({})
    assert r['step_id']=='retry_scan'
    # With a real HA-discovered MIScooter, the config flow must show it by name
    # without initiating a separate Bluetooth connection.
    fake_bt.devices=[Info('D8:9B:B1:50:DD:25','MIScooter5977',[])]
    got=Flow();got.hass=FakeHass();got.context={};got.flow_id='fake-flow-id'
    r=await got.async_step_user()
    assert r['step_id']=='user' and 'MIScooter5977' in list(r['data_schema'].values())[0]['D8:9B:B1:50:DD:25']
    assert 'model' in r['data_schema']
    assert r['data_schema']['sensor_groups']['multiple'] is True
    r=await got.async_step_user({'address':'D8:9B:B1:50:DD:25'})
    assert r['type']=='entry' and r['data']['bluetooth_name']=='MIScooter5977'
    assert r['options']=={'model':AUTO_MODEL,'sensor_groups':[]}
    picked=Flow();picked.hass=FakeHass();picked.context={};picked.flow_id='fake-flow-id'
    await picked.async_step_user()
    r=await picked.async_step_user({'address':'D8:9B:B1:50:DD:25',
        'sensor_groups':['temperatures','riding','retired_group']})
    assert r['options']['sensor_groups']==['riding','temperatures']
    FakeStore.contents['D8:9B:B1:50:DD:25']='25700/12345678'
    saved=Flow();saved.hass=FakeHass();saved.context={};saved.flow_id='fake-flow-id'
    r=await saved.async_step_user()
    assert 'MIScooter5977 (Mi Electric Scooter 1S)' in r['data_schema']['address']['D8:9B:B1:50:DD:25']
    another=Flow();another.hass=FakeHass();another.context={};another.flow_id='fake-flow-id'
    await another.async_step_user()
    r=await another.async_step_user({'address':'D8:9B:B1:50:DD:25','model':'Mi Electric Scooter 1S'})
    assert r['options']['model']=='Mi Electric Scooter 1S'
    # Manual fallback is optional, not required for the normal path.
    manual=Flow();manual.hass=FakeHass();manual.context={};manual.flow_id='fake-flow-id'
    r=await manual.async_step_retry_scan({'manual_address':'D8:9B:B1:50:DD:25','manual_name':'MIScooter5977'})
    assert r['type']=='entry'
    r=await manual.async_step_retry_scan({'manual_address':'NOT-MAC','manual_name':'MIScooter5977'})
    assert r['errors']['manual_address']=='invalid_address'

    # Test actual coordinator write method with a simulated Bleak client.
    ct=parse_source((src/'coordinator.py').read_text())
    cls=next(x for x in ct.body if isinstance(x,ast.ClassDef) and x.name=='ScooterCoordinator')
    method=next(x for x in cls.body if isinstance(x,ast.AsyncFunctionDef) and x.name=='_async_write_packet')
    fake_cls=ast.ClassDef(name='WriteTester', bases=[],keywords=[],body=[method],decorator_list=[])
    wm=ast.Module(body=[ast.ImportFrom(module='__future__',names=[ast.alias(name='annotations')],level=0), fake_cls],type_ignores=[])
    class BleakError(Exception):pass
    class ScooterConnectionError(Exception):pass
    class FakeClient:
        def __init__(self):self.is_connected=True;self.parts=[]
        async def write_gatt_char(self,char,data,response):self.parts.append((bytes(data),response))
    wns={'__builtins__':__builtins__,'Any':object,'BleakError':BleakError,
         'ScooterConnectionError':ScooterConnectionError,'asyncio':asyncio,'_LOGGER':logging.getLogger('test')}
    exec(compile(ast.fix_missing_locations(wm),'<fake_write>','exec'),wns)
    tested=wns['WriteTester']();tested._client=FakeClient();tested._tx_char=types.SimpleNamespace(properties=['write','write-without-response'])
    await tested._async_write_packet(bytes(range(43)))
    assert [len(p[0]) for p in tested._client.parts]==[20,20,3]
    assert all(p[1] is False for p in tested._client.parts)
    print('PASS: empty cache -> rescan form; MIScooter name -> selection and entry; manual fallback; invalid MAC; 43-byte encrypted frame -> 20/20/3 writes')
asyncio.run(main())
