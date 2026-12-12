import importlib
import sys
import types
import unittest
from pathlib import Path
from unittest import mock

from openpilot.pachypilot.cruise.settings import AUTO_FOLLOW_PARAM, CURVE_PARAM, ECO_PARAM, STOCK_ACC_TEST_PARAM
from openpilot.pachypilot.lateral_authority import LATERAL_TEST_PARAM
from openpilot.pachypilot.ui.tests.test_jve_settings import make_policy_cp

BLINDSPOT_HIGHLIGHT_PARAM = "jvePilot.settings.blindspotHighlight"


class FakeParams:
  DEFAULTS = {
    STOCK_ACC_TEST_PARAM: False,
    LATERAL_TEST_PARAM: False,
    AUTO_FOLLOW_PARAM: True,
    CURVE_PARAM: True,
    ECO_PARAM: 1,
    BLINDSPOT_HIGHLIGHT_PARAM: True,
  }

  def __init__(self):
    self.values = {}

  def get_bool(self, key):
    return self.values.get(key, self.DEFAULTS.get(key, False))

  def get(self, key):
    return self.values.get(key)

  def get_default_value(self, key):
    return self.DEFAULTS.get(key)

  def put_bool(self, key, value, block=False):
    self.values[key] = value

  def put(self, key, value, block=False):
    self.values[key] = value


class FakeUIState:
  def __init__(self):
    self.CP = None
    self.started = False
    self.params = FakeParams()

  def is_offroad(self):
    return not self.started

  def add_offroad_transition_callback(self, callback):
    pass


class FakeAction:
  def __init__(self, initial_state=False, enabled=True, selected_index=0):
    self.state = initial_state
    self.selected_button = selected_index
    self._enabled = enabled

  def set_enabled(self, enabled):
    self._enabled = enabled

  @property
  def enabled(self):
    return self._enabled() if callable(self._enabled) else self._enabled

  def set_state(self, state):
    self.state = state

  def set_selected_button(self, index):
    self.selected_button = index


class FakeItem:
  def __init__(self, title="", description=None, action_item=None, **_kwargs):
    self._title = title
    self._description = description
    self.action_item = action_item
    self._enabled = True
    self.visible = True

  @property
  def title(self):
    return self._title() if callable(self._title) else self._title

  @property
  def description(self):
    return self._description() if callable(self._description) else self._description

  @property
  def is_visible(self):
    return self.visible() if callable(self.visible) else self.visible

  def set_visible(self, visible):
    self.visible = visible

  def set_enabled(self, enabled):
    self._enabled = enabled

  @property
  def enabled(self):
    return self._enabled() if callable(self._enabled) else self._enabled

  def show_event(self):
    pass


class FakeWidget:
  def show_event(self):
    pass


class FakeScroller(FakeWidget):
  def __init__(self, items, **_kwargs):
    self.items = items

  def render(self, rect):
    pass


class FakeNavScroller(FakeWidget):
  def __init__(self):
    self._scroller = types.SimpleNamespace(add_widgets=self._add_widgets, items=[])

  def _add_widgets(self, items):
    self._scroller.items.extend(items)

  def _update_state(self):
    pass


class FakeParamControl(FakeItem):
  def __init__(self, title, param, **kwargs):
    super().__init__(title, kwargs.get("description"))
    self.param = param
    self.params = FakeParams()
    self.checked = self.params.get_bool(param)

  def set_checked(self, checked):
    self.checked = checked

  def refresh(self):
    self.set_checked(self.params.get_bool(self.param))


class FakeMultiParamControl(FakeParamControl):
  def __init__(self, title, param, options, **kwargs):
    super().__init__(title, param, **kwargs)
    self.options = options
    self._load_value()

  def _load_value(self):
    self.value = self.options[self.params.get(self.param) or 0]


class FakeGreyButton(FakeParamControl):
  def __init__(self, title, value, **kwargs):
    super().__init__(title, "", **kwargs)
    self.value = value

  def get_value(self):
    return self.value

  def set_value(self, value):
    self.value = value


def fake_toggle_item(title, description, initial_state=False, callback=None, icon="", enabled=True):
  return FakeItem(title, description, FakeAction(initial_state, enabled))


def fake_multiple_button_item(title, description, buttons, selected_index, **kwargs):
  return FakeItem(title, description, FakeAction(selected_index=selected_index))


class TestPachyPilotPanels(unittest.TestCase):
  def setUp(self):
    self.ui_state = FakeUIState()
    modules = {
      "openpilot.common.params": types.SimpleNamespace(Params=FakeParams),
      "openpilot.selfdrive.ui.ui_state": types.SimpleNamespace(ui_state=self.ui_state),
      "openpilot.system.ui.lib.multilang": types.SimpleNamespace(tr=lambda text: text),
      "openpilot.system.ui.widgets": types.SimpleNamespace(Widget=FakeWidget),
      "openpilot.system.ui.widgets.list_view": types.SimpleNamespace(
        ListItem=FakeItem, toggle_item=fake_toggle_item, multiple_button_item=fake_multiple_button_item,
      ),
      "openpilot.system.ui.widgets.scroller_tici": types.SimpleNamespace(Scroller=FakeScroller),
      "openpilot.system.ui.widgets.scroller": types.SimpleNamespace(NavScroller=FakeNavScroller),
      "openpilot.selfdrive.ui.mici.widgets.button": types.SimpleNamespace(
        BigParamControl=FakeParamControl, BigMultiParamToggle=FakeMultiParamControl, GreyBigButton=FakeGreyButton,
      ),
    }
    self.module_names = (
      "openpilot.pachypilot.ui.jve_settings",
      "openpilot.pachypilot.ui.pachypilot_settings",
      "openpilot.pachypilot.ui.pachypilot_settings_mici",
    )
    for name in self.module_names:
      sys.modules.pop(name, None)
    self.modules = mock.patch.dict(sys.modules, modules)
    self.modules.start()
    self.full_module = importlib.import_module("openpilot.pachypilot.ui.pachypilot_settings")
    self.mici_module = importlib.import_module("openpilot.pachypilot.ui.pachypilot_settings_mici")
    self.full = self.full_module.PachyPilotLayout()
    self.mici = self.mici_module.PachyPilotLayoutMici()

  def tearDown(self):
    self.modules.stop()
    for name in self.module_names:
      sys.modules.pop(name, None)

  def test_full_size_fresh_install_keeps_every_control_visible(self):
    self.assertEqual(self.full._status.title, "Vehicle: not detected yet")
    self.assertEqual(set(self.full._vehicle_toggles), {STOCK_ACC_TEST_PARAM, AUTO_FOLLOW_PARAM, CURVE_PARAM, LATERAL_TEST_PARAM})
    for item in (*self.full._vehicle_toggles.values(), self.full._acc_eco, self.full._blindspot):
      self.assertTrue(item.is_visible)
    for item in (*self.full._vehicle_toggles.values(), self.full._acc_eco):
      self.assertFalse(item.action_item.enabled)
    self.assertTrue(self.full._blindspot.action_item.enabled)
    self.assertIn("Start the car once", self.full._vehicle_toggles[STOCK_ACC_TEST_PARAM].description)

  def test_full_size_controls_require_eligible_offroad_car(self):
    self.ui_state.CP = make_policy_cp()
    for item in (*self.full._vehicle_toggles.values(), self.full._acc_eco):
      self.assertTrue(item.action_item.enabled)
    self.ui_state.started = True
    for item in (*self.full._vehicle_toggles.values(), self.full._acc_eco):
      self.assertFalse(item.action_item.enabled)

  def test_full_size_callbacks_reject_disallowed_writes(self):
    self.full._set_vehicle_toggle(True, STOCK_ACC_TEST_PARAM)
    self.assertFalse(self.full._params.get_bool(STOCK_ACC_TEST_PARAM))
    self.ui_state.CP = make_policy_cp()
    self.ui_state.started = True
    self.full._set_vehicle_toggle(True, STOCK_ACC_TEST_PARAM)
    self.assertFalse(self.full._params.get_bool(STOCK_ACC_TEST_PARAM))
    self.ui_state.started = False
    self.full._set_vehicle_toggle(True, STOCK_ACC_TEST_PARAM)
    self.assertTrue(self.full._params.get_bool(STOCK_ACC_TEST_PARAM))
    self.full._set_acc_eco(2)
    self.assertEqual(self.full._params.get(ECO_PARAM), 2)

  def test_mici_fresh_install_keeps_every_control_visible(self):
    vehicle_items = (self.mici._stock_acc, self.mici._auto_follow, self.mici._slow_in_curves,
                     self.mici._acc_eco, self.mici._independent_steering)
    toggles = (self.mici._stock_acc, self.mici._auto_follow, self.mici._slow_in_curves, self.mici._independent_steering)
    self.assertEqual([item.param for item in toggles], [STOCK_ACC_TEST_PARAM, AUTO_FOLLOW_PARAM, CURVE_PARAM, LATERAL_TEST_PARAM])
    items = self.mici._scroller.items
    self.assertIs(items[0], self.mici._stock_acc)
    self.assertEqual(self.mici._status.get_value(), "not detected yet")
    for item in items:
      self.assertTrue(item.is_visible)
    for item in vehicle_items:
      self.assertFalse(item.enabled)
    self.assertTrue(self.mici._blindspot.enabled)
    self.ui_state.CP = make_policy_cp()
    self.mici._update_status()
    self.assertEqual(self.mici._status.get_value(), "eligible")
    for item in vehicle_items:
      self.assertTrue(item.enabled)

  def test_both_settings_menus_register_dedicated_panels(self):
    root = Path(__file__).parents[3]
    full_settings = (root / "selfdrive/ui/layouts/settings/settings.py").read_text()
    mici_settings = (root / "selfdrive/ui/mici/layouts/settings/settings.py").read_text()
    full_toggles = (root / "selfdrive/ui/layouts/settings/toggles.py").read_text()
    mici_driving = (root / "selfdrive/ui/mici/layouts/settings/driving.py").read_text()
    self.assertIn('PanelInfo(tr_noop("PachyPilot"), PachyPilotLayout())', full_settings)
    self.assertIn('SettingsBigButton("pachypilot"', mici_settings)
    self.assertNotIn("pachypilot.ui.jve_settings", full_toggles)
    self.assertNotIn("pachypilot.ui.jve_settings", mici_driving)


if __name__ == "__main__":
  unittest.main()
