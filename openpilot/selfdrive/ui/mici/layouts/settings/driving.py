from openpilot.cereal import log

from openpilot.pachypilot.ui.jve_settings import (
  ACC_ECO_DESCRIPTION_MICI, ACC_ECO_OPTIONS_MICI, ACC_ECO_TITLE_MICI,
  AUTO_FOLLOW_DESCRIPTION_MICI, AUTO_FOLLOW_PARAM, AUTO_FOLLOW_TITLE_MICI,
  BLINDSPOT_HIGHLIGHT_DESCRIPTION_MICI, BLINDSPOT_HIGHLIGHT_PARAM, BLINDSPOT_HIGHLIGHT_TITLE_MICI,
  CURVE_PARAM, ECO_PARAM, SLOW_IN_CURVES_DESCRIPTION_MICI, SLOW_IN_CURVES_TITLE_MICI,
  stock_acc_policy_available,
)
from openpilot.system.ui.widgets.scroller import NavScroller
from openpilot.selfdrive.ui.mici.widgets.button import BigParamControl, BigMultiParamToggle
from openpilot.system.ui.lib.application import gui_app
from openpilot.selfdrive.ui.layouts.settings.common import restart_needed_callback
from openpilot.selfdrive.ui.ui_state import ui_state
from openpilot.selfdrive.ui.mici.layouts.settings.initial_cruise_speed import InitialCruiseSpeedButton

PERSONALITY_TO_INT = log.LongitudinalPersonality.schema.enumerants


class DrivingLayoutMici(NavScroller):
  def __init__(self):
    super().__init__()

    self._personality_toggle = BigMultiParamToggle("driving personality", "LongitudinalPersonality", ["aggressive", "standard", "relaxed"],
                                                   description="Standard is recommended.\n" +
                                                               "Aggressive follows closer, with firmer gas and braking.\n" +
                                                               "Relaxed follows at the same distance as Standard, with gentler acceleration.\n" +
                                                               "Use the steering wheel distance button on supported cars.")
    self._initial_cruise_speed = InitialCruiseSpeedButton()
    self._initial_cruise_speed.set_visible(lambda: ui_state.CP is not None and ui_state.has_longitudinal_control and not ui_state.CP.pcmCruise)
    ldw_toggle = BigParamControl("lane departure warnings", "IsLdwEnabled",
                                 description="Warn when you drift across a detected lane line.\n" +
                                             "Only above 31 mph (50 km/h), with no turn signal.")
    blindspot_highlight_toggle = BigParamControl(BLINDSPOT_HIGHLIGHT_TITLE_MICI, BLINDSPOT_HIGHLIGHT_PARAM,
                                                 description=BLINDSPOT_HIGHLIGHT_DESCRIPTION_MICI)
    self._auto_follow_toggle = BigParamControl(AUTO_FOLLOW_TITLE_MICI, AUTO_FOLLOW_PARAM,
                                                description=AUTO_FOLLOW_DESCRIPTION_MICI)
    self._slow_in_curves_toggle = BigParamControl(SLOW_IN_CURVES_TITLE_MICI, CURVE_PARAM,
                                                   description=SLOW_IN_CURVES_DESCRIPTION_MICI)
    self._acc_eco_toggle = BigMultiParamToggle(ACC_ECO_TITLE_MICI, ECO_PARAM, list(ACC_ECO_OPTIONS_MICI),
                                                description=ACC_ECO_DESCRIPTION_MICI)
    always_on_dm_toggle = BigParamControl("always-on driver monitor", "AlwaysOnDM", description="Monitor the driver even when openpilot is not engaged.")
    enable_openpilot = BigParamControl("enable openpilot", "OpenpilotEnabledToggle", toggle_callback=restart_needed_callback,
                                       description="Enable to use openpilot driver assistance.\n" +
                                                   "Disable to use your car's stock driver assistance.")

    self._scroller.add_widgets([
      self._personality_toggle,
      self._initial_cruise_speed,
      self._auto_follow_toggle,
      self._acc_eco_toggle,
      self._slow_in_curves_toggle,
      always_on_dm_toggle,
      ldw_toggle,
      blindspot_highlight_toggle,
      enable_openpilot,
    ])

    # Toggle lists
    self._refresh_toggles = (
      ("IsLdwEnabled", ldw_toggle),
      (AUTO_FOLLOW_PARAM, self._auto_follow_toggle),
      (CURVE_PARAM, self._slow_in_curves_toggle),
      (BLINDSPOT_HIGHLIGHT_PARAM, blindspot_highlight_toggle),
      ("AlwaysOnDM", always_on_dm_toggle),
      ("OpenpilotEnabledToggle", enable_openpilot),
    )

    enable_openpilot.set_enabled(lambda: not ui_state.engaged)
    always_on_dm_toggle.set_enabled(not ui_state.params.get_bool("AlwaysOnDMLock"))
    for item in (self._auto_follow_toggle, self._acc_eco_toggle, self._slow_in_curves_toggle):
      item.set_visible(lambda: stock_acc_policy_available(ui_state.CP))
      item.set_enabled(ui_state.is_offroad)

    if ui_state.params.get_bool("ShowDebugInfo"):
      gui_app.set_show_touches(True)
      gui_app.set_show_fps(True)

    ui_state.add_engaged_transition_callback(self._update_toggles)

  def _update_state(self):
    super()._update_state()

    if ui_state.sm.updated["selfdriveState"]:
      personality = PERSONALITY_TO_INT[ui_state.sm["selfdriveState"].personality]
      if personality != ui_state.personality and ui_state.started:
        self._personality_toggle.set_value(self._personality_toggle._options[personality])
      ui_state.personality = personality

  def show_event(self):
    super().show_event()
    self._update_toggles()

  def _update_toggles(self):
    ui_state.update_params()
    self._initial_cruise_speed.refresh()
    self._acc_eco_toggle._load_value()

    if ui_state.CP is not None:
      self._personality_toggle.set_visible(ui_state.has_longitudinal_control)

    # Refresh toggles from params to mirror external changes
    for key, item in self._refresh_toggles:
      item.set_checked(ui_state.params.get_bool(key))
