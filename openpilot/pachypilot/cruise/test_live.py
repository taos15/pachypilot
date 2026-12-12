import unittest
from dataclasses import dataclass, replace
from typing import Any

from opendbc.car.car_helpers import interfaces
from opendbc.car.chrysler.values import CAR
from opendbc.car.structs import car
from openpilot.pachypilot.cruise.driver_session import SETTLING_WINDOW_NS
from openpilot.pachypilot.cruise.live import CruiseTargets, LiveCruise, is_2025_pacifica_phev
from openpilot.pachypilot.cruise.settings import CruiseSettings


@dataclass(frozen=True)
class Readback:
  observed_at_ns: int
  follow_distance_bars: int = 0
  observed_set_speed_mps: float = 30.0
  manual_speed_pressed: bool = False
  manual_gap_pressed: bool = False
  manual_cancel_pressed: bool = False
  manual_engage_pressed: bool = False
  manual_main_pressed: bool = False


class TestVehicleScope(unittest.TestCase):
  def test_stock_2025_exact_match_only(self):
    platform = CAR.CHRYSLER_PACIFICA_2019_HYBRID
    cp = interfaces[platform].get_non_essential_params(platform)
    self.assertFalse(is_2025_pacifica_phev(cp))
    cp.carVin = '2C4RC1N70SR000000'
    self.assertFalse(is_2025_pacifica_phev(cp))
    cp.fingerprintSource = car.CarParams.FingerprintSource.fw
    fw = cp.init('carFw', 2)
    fw[0].ecu = car.CarParams.Ecu.eps
    fw[0].fwVersion = b'test EPS'
    self.assertFalse(is_2025_pacifica_phev(cp))
    fw[1].ecu = car.CarParams.Ecu.fwdRadar
    fw[1].fwVersion = b'test radar'
    self.assertTrue(is_2025_pacifica_phev(cp))
    cp.fuzzyFingerprint = True
    self.assertFalse(is_2025_pacifica_phev(cp))
    cp.fuzzyFingerprint = False
    cp.carVin = '2C4RC1N70RR000000'
    self.assertFalse(is_2025_pacifica_phev(cp))


class TestLiveCruise(unittest.TestCase):
  def setUp(self):
    self.controller = LiveCruise(CruiseSettings(metric=True))
    self.t = 1_000_000_000
    self.cs = car.CarState.new_message(canValid=True, vEgo=22.0, cruiseState={'available': True})

  def tick(self, readback_overrides=None, **overrides):
    self.t += 10_000_000
    readback = replace(Readback(self.t), **(readback_overrides or {}))
    args: dict[str, Any] = {
      'cs': self.cs,
      'readback': readback,
      'now_ns': self.t,
      'policy_at_ns': self.t,
      'speeds': (23.0, 23.0),
      'accels': (0.0, 0.0),
      'throttle_probability': 0.5,
      'desired_curvature': 0.0,
      'app_active': True,
      'driver_monitor_ok': True,
      'safety_ok': True,
      'stock_request': False,
    }
    return self.controller.update(**(args | overrides))

  def engage(self):
    self.assertEqual(self.tick(), CruiseTargets())
    self.cs.cruiseState.enabled = True
    self.assertEqual(self.tick({'manual_engage_pressed': True}), CruiseTargets())
    self.t += SETTLING_WINDOW_NS
    return self.tick()

  def test_verified_engagement_requests_both_targets(self):
    targets = self.engage()
    self.assertAlmostEqual(targets.speed_mps, 23.0555556)
    self.assertEqual(targets.gap_bars, 2)

  def test_no_inferred_engagement(self):
    self.tick()
    self.cs.cruiseState.enabled = True
    self.assertEqual(self.tick(), CruiseTargets())
    self.t += SETTLING_WINDOW_NS
    self.assertEqual(self.tick(), CruiseTargets())

  def test_driver_gap_override_short_press_disables_long_press_restores(self):
    self.engage()
    self.assertEqual(self.tick({'manual_gap_pressed': True}), CruiseTargets())
    self.assertIsNone(self.tick().gap_bars)
    for _ in range(51):
      self.assertEqual(self.tick({'manual_gap_pressed': True}), CruiseTargets())
    self.assertEqual(self.tick().gap_bars, 2)

  def test_panda_revocation_requires_new_engagement(self):
    self.engage()
    self.assertEqual(self.tick(safety_ok=False), CruiseTargets())
    self.assertEqual(self.tick(), CruiseTargets())

  def test_planner_pause_rechecks_while_acc_stays_active(self):
    self.engage()
    self.assertEqual(self.tick(policy_at_ns=0), CruiseTargets())
    self.assertIsNotNone(self.tick().speed_mps)

  def test_empty_poll_pauses_but_expired_readback_revokes(self):
    self.engage()
    self.assertEqual(self.tick(stock_request=True), CruiseTargets())
    self.assertIsNotNone(self.tick().speed_mps)
    self.assertEqual(self.tick(readback=None, stock_request=True), CruiseTargets())
    self.assertEqual(self.tick(), CruiseTargets())

  def test_malformed_trajectory_blocks_both_targets(self):
    self.engage()
    self.assertEqual(self.tick(speeds=(23.0, float('inf'))), CruiseTargets())
    self.assertEqual(self.tick(accels=(0.0, float('nan'))), CruiseTargets())
    self.assertEqual(self.tick(speeds=(23.0, -1.0)), CruiseTargets())

  def test_cancel_and_brake_end_automation(self):
    for cancel in (False, True):
      with self.subTest(cancel=cancel):
        self.setUp()
        self.engage()
        self.cs.brakePressed = not cancel
        self.assertEqual(self.tick({'manual_cancel_pressed': cancel}), CruiseTargets())
        self.cs.brakePressed = False
        self.assertEqual(self.tick(), CruiseTargets())

  def test_acc_main_during_engagement_revokes_automation(self):
    self.engage()
    self.assertEqual(self.tick({'manual_main_pressed': True}), CruiseTargets())
    self.assertEqual(self.tick(), CruiseTargets())
