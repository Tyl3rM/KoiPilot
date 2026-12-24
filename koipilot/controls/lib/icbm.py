#!/usr/bin/env python3
"""
ICBM - Intelligent Cruise Button Management
===========================================

Cooperative set-speed management for Nissan ProPILOT platforms whose factory ACC
is the sole longitudinal controller (e.g. NISSAN_ROGUE). openpilot has no
longitudinal actuation path on these cars, so a predictive curve/limit target
cannot be applied directly. ICBM bridges that gap by expressing the target
through the vehicle's own cruise-control interface: it requests the factory ACC
to adopt a lower (or restored) set speed using the same momentary SET-/RES+
button messages a driver produces from the steering-wheel stalk.

Design boundaries (all enforced here and, independently, in panda):
  * ICBM commands NO throttle, brake, or steering. The factory ACC performs the
    actual deceleration with its own control laws; AEB and gap control remain
    entirely in the factory domain and are always authoritative.
  * A single request corresponds to one momentary button tap (one set-speed
    unit). Taps are paced to a human cadence, never a continuous hold.
  * ICBM only ever drives the factory set speed toward the arbitrated target,
    which is bounded above by the driver's own set speed (the baseline). It
    never requests a speed above that baseline.
  * If the driver is operating the stalk, ICBM yields completely (no message),
    resolving driver/software contention in the driver's favour, and re-baselines
    to whatever the driver selected.

This is a driver-assistance aid, not an autonomous function, and is not developed
to an automotive functional-safety standard. It must be validated on a closed
course before public-road use and ships disabled by default.
"""
import math
from enum import IntEnum

from openpilot.common.conversions import Conversions as CV


class CruiseButton(IntEnum):
  NONE = 0
  SET_DECEL = 1   # factory "SET/coast (-)": lowers set speed by one unit per tap
  RES_ACCEL = 2   # factory "RES/accel (+)": raises set speed by one unit per tap


# --- Human-cadence tap shaping (100 Hz control loop; DT_CTRL = 0.01 s) --------
# One tap = PRESS_FRAMES asserted, then at least RELEASE_FRAMES released. This
# produces discrete single-unit changes (never a continuous hold) at a rate a
# human hand can reproduce. These are deliberately kept INSIDE the independent
# panda envelope below (PRESS < panda max, RELEASE > panda min gap).
PRESS_FRAMES = 7          # 70 ms asserted per tap
RELEASE_FRAMES = 25       # >= 250 ms released between taps -> <= ~3.1 taps/s

# --- Panda-side envelope (mirrored in board/safety/safety_nissan.h) -----------
# Exposed here so the application stays provably within the firmware limits and
# so tests can assert the relationship. The panda numbers are the hard ceiling;
# the application numbers above are the soft, human-cadence target.
PANDA_MAX_PRESS_FRAMES = 10   # firmware rejects a press held longer than this
PANDA_MIN_GAP_FRAMES = 20     # firmware requires at least this many released frames

# Act only on a whole-unit error, with hysteresis so we do not hunt around the
# boundary once the target is reached.
ENGAGE_ERROR_UNITS = 1        # start tapping when |error| >= 1 set-speed unit
RELEASE_ERROR_UNITS = 0       # stop when error has been fully removed

# Never request a factory set speed below this. ProPILOT will not hold an
# arbitrarily low set speed; below this the longitudinal task is handed back to
# the driver. Kept consistent with the planner's CRUISING_SPEED floor (5 m/s).
MIN_SET_SPEED = 5.0  # m/s (~11 mph)

# Do not emit RES+ (raise set speed) below this ground speed. Prevents a stop-and-go
# ProPILOT resume/launch being triggered from a stop by a set-speed restore.
RES_MIN_VEGO = 5.0  # m/s (~11 mph)

# Reject constraint targets outside this plausible band. A missing/stale producer
# reads as 0.0, which must NOT be interpreted as "slow to the floor".
CONSTRAINT_MAX = 60.0  # m/s (~134 mph); above any real set speed


class Icbm:
  def __init__(self):
    self.reset()

  def reset(self):
    self._press_frames_remaining = 0
    self._release_frames_remaining = 0
    self._active_button = CruiseButton.NONE
    self._baseline_set_speed = None   # driver's intended set speed, m/s
    self._resync = True               # recapture baseline on next idle frame

  def _unit(self, is_metric):
    # One set-speed increment in m/s.
    return CV.KPH_TO_MS if is_metric else CV.MPH_TO_MS

  def update(self, enabled, cruise_engaged, driver_cruise_button_pressed,
             measured_set_speed, constraint_v, is_metric, v_ego=None):
    """
    Returns the CruiseButton to assert on THIS control frame (possibly NONE).

    enabled                       : openpilot is enabled
    cruise_engaged                : factory ACC is currently engaged
    driver_cruise_button_pressed  : the driver is pressing any stalk cruise button
    measured_set_speed            : factory set speed read back from HUD, m/s
    constraint_v                  : predictive target (min of curve/limit), m/s.
                                    NOT the openpilot v_cruise (that is circular on
                                    a pcmCruise car); the raw constraint speed. Pass
                                    None (or a non-positive value) when no fresh,
                                    valid target is available.
    is_metric                     : set-speed units are km/h (True) or mph (False).
                                    MUST match the unit of measured_set_speed (i.e.
                                    the cluster's HUD unit), not a display preference.
    v_ego                         : current ground speed, m/s. RES+ is suppressed
                                    below RES_MIN_VEGO. None disables that guard.
    """
    active = bool(enabled) and bool(cruise_engaged)

    # Yield entirely to the driver, and to any non-active state. Releasing the
    # button (returning NONE) is the safe default the factory system expects.
    if not active or driver_cruise_button_pressed:
      self._press_frames_remaining = 0
      self._release_frames_remaining = 0
      self._active_button = CruiseButton.NONE
      # A driver stalk press (or a disengage) invalidates our baseline.
      if driver_cruise_button_pressed or not active:
        self._resync = True
      return CruiseButton.NONE

    if measured_set_speed is None or measured_set_speed <= 0.0:
      # No valid factory set speed (e.g. HUD sentinel). Do nothing.
      return CruiseButton.NONE

    # Reject stale / implausible constraint data. A missing or zero target (e.g.
    # the producer has not run this cycle) reads as 0.0 and must NOT be treated as
    # a legitimate "slow to the floor" request — that would command a sustained,
    # unwanted deceleration on a moving car.
    if constraint_v is None or not math.isfinite(constraint_v) \
       or constraint_v <= 0.0 or constraint_v > CONSTRAINT_MAX:
      self._press_frames_remaining = 0
      self._release_frames_remaining = 0
      self._active_button = CruiseButton.NONE
      self._resync = True   # recapture baseline once valid data resumes
      return CruiseButton.NONE

    # (Re)capture the driver's baseline set speed once we are settled and idle.
    idle = self._press_frames_remaining == 0 and self._release_frames_remaining == 0
    if self._resync and idle:
      self._baseline_set_speed = measured_set_speed
      self._resync = False
    if self._baseline_set_speed is None:
      self._baseline_set_speed = measured_set_speed

    # Desired factory set speed: the predictive constraint, floored at the
    # minimum holdable speed and capped at the driver's baseline. This is what
    # makes ICBM incapable of requesting a speed above the driver's selection.
    desired = min(max(constraint_v, MIN_SET_SPEED), self._baseline_set_speed)

    unit = self._unit(is_metric)
    error_units = int(round((desired - measured_set_speed) / unit))

    # RES+ (raise set speed) is gated on ground speed; SET- (slow) is always allowed.
    res_allowed = v_ego is None or v_ego >= RES_MIN_VEGO

    return self._step(error_units, res_allowed)

  def _step(self, error_units, res_allowed):
    # Continue an in-progress press.
    if self._press_frames_remaining > 0:
      self._press_frames_remaining -= 1
      return self._active_button

    # Enforce the release gap between taps.
    if self._release_frames_remaining > 0:
      self._release_frames_remaining -= 1
      return CruiseButton.NONE

    # Idle: decide whether to start a new tap. Hysteresis: once within
    # RELEASE_ERROR_UNITS of target, emit nothing.
    if error_units <= -ENGAGE_ERROR_UNITS:
      self._active_button = CruiseButton.SET_DECEL
    elif error_units >= ENGAGE_ERROR_UNITS and res_allowed:
      self._active_button = CruiseButton.RES_ACCEL
    else:
      self._active_button = CruiseButton.NONE
      return CruiseButton.NONE

    # Begin one tap: assert now, then guarantee the release gap before the next.
    self._press_frames_remaining = PRESS_FRAMES - 1
    self._release_frames_remaining = RELEASE_FRAMES
    return self._active_button


# Static consistency guarantee: the application cadence must sit strictly inside
# the independent panda envelope. Enforced at import so a careless retune of the
# constants above cannot silently exceed the firmware limits.
assert PRESS_FRAMES <= PANDA_MAX_PRESS_FRAMES, "ICBM press exceeds panda max press"
assert RELEASE_FRAMES >= PANDA_MIN_GAP_FRAMES, "ICBM release below panda min gap"
