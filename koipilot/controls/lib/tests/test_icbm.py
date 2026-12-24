#!/usr/bin/env python3
"""
Unit tests for ICBM (Intelligent Cruise Button Management).

These verify the property the safety case depends on: that generated cruise-button
requests stay within benign, human-reproducible input frequencies and never exceed
the rates the panda firmware will accept, while correctly and only ever driving the
factory set speed toward a target bounded by the driver's own selection.

Run:  python -m unittest koipilot.controls.lib.tests.test_icbm
"""
import unittest

from openpilot.common.conversions import Conversions as CV
from openpilot.koipilot.controls.lib.icbm import (
  Icbm, CruiseButton,
  PRESS_FRAMES, RELEASE_FRAMES,
  PANDA_MAX_PRESS_FRAMES, PANDA_MIN_GAP_FRAMES,
  MIN_SET_SPEED,
)

CONTROL_HZ = 100.0            # DT_CTRL = 0.01 s
MPH = CV.MPH_TO_MS
# A comfortably faster-than-any-human ceiling. A real hand taps well below this.
MAX_HUMAN_TAPS_PER_SEC = 6.0


def _run(icbm, frames, *, enabled=True, engaged=True, driver=False,
         set_speed=70 * MPH, constraint=70 * MPH, is_metric=False, v_ego=25.0,
         close_loop=False):
  """Drive the controller for `frames` frames, returning the per-frame button list.

  If close_loop is True, each *completed* tap adjusts the simulated factory set
  speed by one unit (SET- lowers, RES+ raises), modelling the car's response so
  convergence and overshoot can be checked.
  """
  out = []
  ss = set_speed
  prev = CruiseButton.NONE
  unit = CV.KPH_TO_MS if is_metric else CV.MPH_TO_MS
  for _ in range(frames):
    b = icbm.update(enabled, engaged, driver, ss, constraint, is_metric, v_ego)
    out.append(b)
    if close_loop:
      # A tap registers on its rising edge (one momentary press -> one unit).
      if b != CruiseButton.NONE and prev == CruiseButton.NONE:
        ss += unit if b == CruiseButton.RES_ACCEL else -unit
    prev = b
  return out, ss


def _taps(buttons):
  """Count rising edges (distinct taps) in a per-frame button stream."""
  taps = 0
  prev = CruiseButton.NONE
  for b in buttons:
    if b != CruiseButton.NONE and prev == CruiseButton.NONE:
      taps += 1
    prev = b
  return taps


def _runs(buttons):
  """Return list of (button, run_length) for contiguous asserted spans."""
  runs = []
  cur, n = CruiseButton.NONE, 0
  for b in buttons:
    if b == cur:
      n += 1
    else:
      if cur != CruiseButton.NONE:
        runs.append((cur, n))
      cur, n = b, 1
  if cur != CruiseButton.NONE:
    runs.append((cur, n))
  return runs


class TestIcbmGating(unittest.TestCase):
  def test_disengaged_emits_nothing(self):
    icbm = Icbm()
    buttons, _ = _run(icbm, 500, enabled=False, constraint=40 * MPH)
    self.assertTrue(all(b == CruiseButton.NONE for b in buttons))

  def test_cruise_not_engaged_emits_nothing(self):
    icbm = Icbm()
    buttons, _ = _run(icbm, 500, engaged=False, constraint=40 * MPH)
    self.assertTrue(all(b == CruiseButton.NONE for b in buttons))

  def test_yields_to_driver(self):
    icbm = Icbm()
    buttons, _ = _run(icbm, 500, driver=True, constraint=40 * MPH)
    self.assertTrue(all(b == CruiseButton.NONE for b in buttons),
                    "ICBM must release the button whenever the driver is on the stalk")

  def test_deadband_no_press_when_on_target(self):
    icbm = Icbm()
    buttons, _ = _run(icbm, 500, set_speed=65 * MPH, constraint=65 * MPH)
    self.assertEqual(_taps(buttons), 0)

  def test_invalid_set_speed_emits_nothing(self):
    icbm = Icbm()
    buttons, _ = _run(icbm, 200, set_speed=0.0, constraint=40 * MPH)
    self.assertTrue(all(b == CruiseButton.NONE for b in buttons))

  def test_stale_zero_constraint_emits_nothing(self):
    # A missing/stale producer publishes 0.0 -> must NOT be read as "slow to floor".
    icbm = Icbm()
    buttons, _ = _run(icbm, 500, set_speed=70 * MPH, constraint=0.0, close_loop=True)
    self.assertTrue(all(b == CruiseButton.NONE for b in buttons),
                    "a 0.0 target must never command deceleration")

  def test_none_constraint_emits_nothing(self):
    icbm = Icbm()
    buttons = [icbm.update(True, True, False, 70 * MPH, None, False, 25.0)
               for _ in range(200)]
    self.assertTrue(all(b == CruiseButton.NONE for b in buttons))

  def test_implausible_constraint_emits_nothing(self):
    icbm = Icbm()
    buttons, _ = _run(icbm, 200, set_speed=70 * MPH, constraint=500.0)
    self.assertTrue(all(b == CruiseButton.NONE for b in buttons))


class TestIcbmDirection(unittest.TestCase):
  def test_decel_uses_set_button(self):
    icbm = Icbm()
    buttons, _ = _run(icbm, 300, set_speed=70 * MPH, constraint=55 * MPH)
    asserted = {b for b in buttons if b != CruiseButton.NONE}
    self.assertEqual(asserted, {CruiseButton.SET_DECEL})

  def test_accel_uses_res_button(self):
    # Baseline captured at 70; measured currently 55; constraint back up at 70.
    icbm = Icbm()
    # First establish a baseline of 70 while on target...
    _run(icbm, 10, set_speed=70 * MPH, constraint=70 * MPH)
    # ...then ask to restore from a lower measured set speed.
    buttons, _ = _run(icbm, 300, set_speed=55 * MPH, constraint=70 * MPH)
    asserted = {b for b in buttons if b != CruiseButton.NONE}
    self.assertEqual(asserted, {CruiseButton.RES_ACCEL})

  def test_never_requests_above_driver_baseline(self):
    # Baseline 60 mph; a constraint above baseline must not produce RES+.
    icbm = Icbm()
    buttons, _ = _run(icbm, 500, set_speed=60 * MPH, constraint=90 * MPH)
    self.assertEqual(_taps(buttons), 0,
                     "constraint above the driver baseline must never raise set speed")

  def test_never_below_min_set_speed(self):
    icbm = Icbm()
    # Constraint far below the floor; ICBM should stop at MIN_SET_SPEED, not below.
    _buttons, ss = _run(icbm, 4000, set_speed=40 * MPH, constraint=1.1,
                        close_loop=True)
    self.assertGreaterEqual(ss, MIN_SET_SPEED - 1.0 * MPH)

  def test_res_suppressed_at_standstill(self):
    # Restoring set speed via RES+ must not fire at a stop (stop-and-go resume hazard).
    icbm = Icbm()
    _run(icbm, 10, set_speed=70 * MPH, constraint=70 * MPH, v_ego=25.0)   # baseline 70
    buttons, _ = _run(icbm, 500, set_speed=55 * MPH, constraint=70 * MPH, v_ego=0.0)
    self.assertNotIn(CruiseButton.RES_ACCEL, buttons,
                     "RES+ must be suppressed below RES_MIN_VEGO")

  def test_set_decel_still_allowed_at_low_speed(self):
    # Deceleration is always permitted, even at low ground speed.
    icbm = Icbm()
    buttons, _ = _run(icbm, 300, set_speed=40 * MPH, constraint=25 * MPH, v_ego=3.0)
    self.assertIn(CruiseButton.SET_DECEL, buttons)


class TestIcbmCadence(unittest.TestCase):
  def test_single_tap_is_one_press_run(self):
    icbm = Icbm()
    buttons, _ = _run(icbm, PRESS_FRAMES, set_speed=70 * MPH, constraint=40 * MPH)
    runs = _runs(buttons)
    self.assertEqual(len(runs), 1)
    self.assertEqual(runs[0], (CruiseButton.SET_DECEL, PRESS_FRAMES))

  def test_press_and_release_widths(self):
    icbm = Icbm()
    buttons, _ = _run(icbm, 600, set_speed=90 * MPH, constraint=40 * MPH)
    # Every asserted run is exactly PRESS_FRAMES long (never a continuous hold).
    for _btn, length in _runs(buttons):
      self.assertEqual(length, PRESS_FRAMES)
    # Every gap between taps is at least RELEASE_FRAMES.
    gap = 0
    gaps = []
    started = False
    prev = CruiseButton.NONE
    for b in buttons:
      if b == CruiseButton.NONE:
        if started:
          gap += 1
      else:
        if prev == CruiseButton.NONE and started:
          gaps.append(gap)
        gap = 0
        started = True
      prev = b
    self.assertTrue(gaps, "expected multiple taps")
    self.assertTrue(all(g >= RELEASE_FRAMES for g in gaps))

  def test_tap_rate_is_human(self):
    icbm = Icbm()
    seconds = 5
    buttons, _ = _run(icbm, int(CONTROL_HZ * seconds), set_speed=120 * MPH,
                      constraint=40 * MPH)
    taps_per_sec = _taps(buttons) / seconds
    self.assertLessEqual(taps_per_sec, MAX_HUMAN_TAPS_PER_SEC)
    # Steady-state rate is CONTROL_HZ / period; a finite window that starts on a
    # tap can include one extra boundary tap, hence the +1/seconds allowance.
    steady_state = CONTROL_HZ / (PRESS_FRAMES + RELEASE_FRAMES)
    self.assertLessEqual(taps_per_sec, steady_state + 1.0 / seconds + 1e-6)


class TestIcbmPandaEnvelope(unittest.TestCase):
  def test_application_stays_inside_firmware_limits(self):
    # Static guarantee: soft cadence is strictly inside the hard firmware envelope.
    self.assertLessEqual(PRESS_FRAMES, PANDA_MAX_PRESS_FRAMES)
    self.assertGreaterEqual(RELEASE_FRAMES, PANDA_MIN_GAP_FRAMES)

  def test_no_asserted_run_exceeds_firmware_max_press(self):
    icbm = Icbm()
    buttons, _ = _run(icbm, 1000, set_speed=120 * MPH, constraint=40 * MPH)
    for _btn, length in _runs(buttons):
      self.assertLessEqual(length, PANDA_MAX_PRESS_FRAMES)

  def test_every_gap_meets_firmware_min(self):
    icbm = Icbm()
    buttons, _ = _run(icbm, 1000, set_speed=120 * MPH, constraint=40 * MPH)
    # Reconstruct inter-tap gaps and assert each satisfies the firmware minimum.
    lengths = []
    cur, n = None, 0
    for b in buttons:
      key = (b == CruiseButton.NONE)
      if key == (cur is True) and cur is not None:
        n += 1
      else:
        if cur is True:
          lengths.append(n)
        cur, n = key, 1
    for g in lengths:
      self.assertGreaterEqual(g, PANDA_MIN_GAP_FRAMES)


class TestIcbmMutualExclusion(unittest.TestCase):
  def test_never_both_buttons_same_frame(self):
    # The API returns a single enum, so SET and RES can never co-assert. Assert it
    # over a run that changes direction to be sure state transitions are clean.
    icbm = Icbm()
    a, _ = _run(icbm, 300, set_speed=80 * MPH, constraint=50 * MPH)      # decel
    b, _ = _run(icbm, 300, set_speed=50 * MPH, constraint=80 * MPH)      # then restore
    for btn in a + b:
      self.assertIn(btn, (CruiseButton.NONE, CruiseButton.SET_DECEL, CruiseButton.RES_ACCEL))


class TestIcbmConvergence(unittest.TestCase):
  def test_converges_and_stops_without_hunting(self):
    icbm = Icbm()
    _run(icbm, 10, set_speed=70 * MPH, constraint=70 * MPH)   # baseline 70
    buttons, ss = _run(icbm, 6000, set_speed=70 * MPH, constraint=55 * MPH,
                       close_loop=True)
    # Reaches the target within one unit...
    self.assertAlmostEqual(ss, 55 * MPH, delta=1.0 * MPH)
    # ...and then stops (no taps in the final second once settled).
    tail = buttons[-int(CONTROL_HZ):]
    self.assertEqual(_taps(tail), 0, "must not hunt around the target")

  def test_restores_to_baseline_after_constraint_lifts(self):
    icbm = Icbm()
    _run(icbm, 10, set_speed=65 * MPH, constraint=65 * MPH)   # baseline 65
    # Curve: constraint drops; ICBM slows the car down.
    _b1, ss = _run(icbm, 6000, set_speed=65 * MPH, constraint=50 * MPH, close_loop=True)
    self.assertAlmostEqual(ss, 50 * MPH, delta=1.0 * MPH)
    # Curve over: constraint returns to baseline; ICBM restores, not beyond.
    b2, ss2 = _run(icbm, 6000, set_speed=ss, constraint=65 * MPH, close_loop=True)
    self.assertAlmostEqual(ss2, 65 * MPH, delta=1.0 * MPH)
    self.assertTrue(all(b != CruiseButton.SET_DECEL for b in b2[-100:]))


if __name__ == "__main__":
  unittest.main()
