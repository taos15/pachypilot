"""Dedicated PachyPilot settings panel for the compact mici UI."""

from openpilot.pachypilot.cruise.settings import AUTO_FOLLOW_PARAM, CURVE_PARAM, ECO_PARAM, STOCK_ACC_TEST_PARAM
from openpilot.pachypilot.lateral_authority import LATERAL_TEST_PARAM
from openpilot.pachypilot.ui.jve_settings import (
  ACC_ECO_DESCRIPTION_MICI, ACC_ECO_OPTIONS_MICI, ACC_ECO_TITLE_MICI,
  AUTO_FOLLOW_DESCRIPTION_MICI, AUTO_FOLLOW_TITLE_MICI,
  BLINDSPOT_HIGHLIGHT_DESCRIPTION_MICI, BLINDSPOT_HIGHLIGHT_PARAM, BLINDSPOT_HIGHLIGHT_TITLE_MICI,
  LATERAL_TEST_DESCRIPTION, LATERAL_TEST_TITLE_MICI,
  SETTING_INSTRUCTIONS, SLOW_IN_CURVES_DESCRIPTION_MICI, SLOW_IN_CURVES_TITLE_MICI,
  STOCK_ACC_TEST_DESCRIPTION, STOCK_ACC_TEST_TITLE_MICI,
  vehicle_settings_enabled, vehicle_status,
)
from openpilot.selfdrive.ui.mici.widgets.button import BigMultiParamToggle, BigParamControl, GreyBigButton
from openpilot.selfdrive.ui.ui_state import ui_state
from openpilot.system.ui.widgets.scroller import NavScroller


def _vehicle_setting_description(description: str) -> str:
  return f"{description}\n{SETTING_INSTRUCTIONS}"


class PachyPilotLayoutMici(NavScroller):
  def __init__(self):
    super().__init__()

    self._status = GreyBigButton(
      "vehicle status", "not detected yet",
      description="PachyPilot experimental and policy settings support only the 2025 Pacifica Hybrid. " +
                  "Start the car once for detection. Park to change them; they apply on your next drive.",
    )
    self._stock_acc = BigParamControl(
      STOCK_ACC_TEST_TITLE_MICI, STOCK_ACC_TEST_PARAM,
      description=_vehicle_setting_description(STOCK_ACC_TEST_DESCRIPTION),
    )
    self._auto_follow = BigParamControl(
      AUTO_FOLLOW_TITLE_MICI, AUTO_FOLLOW_PARAM,
      description=_vehicle_setting_description(AUTO_FOLLOW_DESCRIPTION_MICI),
    )
    self._slow_in_curves = BigParamControl(
      SLOW_IN_CURVES_TITLE_MICI, CURVE_PARAM,
      description=_vehicle_setting_description(SLOW_IN_CURVES_DESCRIPTION_MICI),
    )
    self._acc_eco = BigMultiParamToggle(
      ACC_ECO_TITLE_MICI, ECO_PARAM, list(ACC_ECO_OPTIONS_MICI),
      description=_vehicle_setting_description(ACC_ECO_DESCRIPTION_MICI),
    )
    self._independent_steering = BigParamControl(
      LATERAL_TEST_TITLE_MICI, LATERAL_TEST_PARAM,
      description=_vehicle_setting_description(LATERAL_TEST_DESCRIPTION),
    )
    self._blindspot = BigParamControl(
      BLINDSPOT_HIGHLIGHT_TITLE_MICI, BLINDSPOT_HIGHLIGHT_PARAM,
      description=BLINDSPOT_HIGHLIGHT_DESCRIPTION_MICI,
    )

    self._scroller.add_widgets([
      self._stock_acc,
      self._status,
      self._auto_follow,
      self._slow_in_curves,
      self._acc_eco,
      self._independent_steering,
      self._blindspot,
    ])
    for item in (self._stock_acc, self._auto_follow, self._slow_in_curves, self._acc_eco, self._independent_steering):
      item.set_enabled(lambda: vehicle_settings_enabled(ui_state.CP, ui_state.is_offroad()))

    self._refresh_toggles = (
      (STOCK_ACC_TEST_PARAM, self._stock_acc),
      (AUTO_FOLLOW_PARAM, self._auto_follow),
      (CURVE_PARAM, self._slow_in_curves),
      (LATERAL_TEST_PARAM, self._independent_steering),
      (BLINDSPOT_HIGHLIGHT_PARAM, self._blindspot),
    )
    ui_state.add_offroad_transition_callback(self._refresh_values)
    self._update_status()

  def _update_status(self) -> None:
    value = vehicle_status(ui_state.CP)[0].removeprefix("Vehicle: ").lower()
    if self._status.get_value() != value:
      self._status.set_value(value)

  def _update_state(self) -> None:
    super()._update_state()
    self._update_status()

  def _refresh_values(self) -> None:
    for _param, item in self._refresh_toggles:
      item.refresh()
    self._acc_eco._load_value()

  def show_event(self) -> None:
    super().show_event()
    self._update_status()
    self._refresh_values()
