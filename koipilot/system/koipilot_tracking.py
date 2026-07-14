#!/usr/bin/env python3
import json

from cereal import log
from openpilot.common.conversions import Conversions as CV
from openpilot.common.realtime import DT_MDL
from openpilot.selfdrive.controls.controlsd import ACTIVE_STATES, KoiPilotEventName, State
from openpilot.selfdrive.controls.lib.drive_helpers import V_CRUISE_MAX
from openpilot.selfdrive.controls.lib.events import KOIPILOT_EVENT_NAME
from openpilot.selfdrive.ui.soundd import KoiPilotAudibleAlert

from openpilot.koipilot.common.koipilot_utilities import clean_model_name
from openpilot.koipilot.common.koipilot_variables import params
from openpilot.koipilot.controls.lib.weather_checker import WEATHER_CATEGORIES

RANDOM_EVENT_START = KoiPilotEventName.accel30
RANDOM_EVENT_END = KoiPilotEventName.youveGotMail

class KoiPilotTracking:
  def __init__(self, koipilot_planner, koipilot_toggles):
    self.koipilot_events = koipilot_planner.koipilot_events
    self.koipilot_weather = koipilot_planner.koipilot_weather

    self.koipilot_stats = json.loads(params.get("KoiPilotStats") or "{}")
    self.koipilot_stats.setdefault("AOLTime", self.koipilot_stats.get("TotalAOLTime", 0))
    self.koipilot_stats.setdefault("LateralTime", self.koipilot_stats.get("TotalLateralTime", 0))
    self.koipilot_stats.setdefault("LongitudinalTime", self.koipilot_stats.get("TotalLongitudinalTime", 0))
    self.koipilot_stats.setdefault("TrackedTime", self.koipilot_stats.get("TotalTrackedTime", 0))

    self.koipilot_stats = {
      key: (
        {sub_key: sub_value for sub_key, sub_value in value.items() if sub_key.lower() != "unknown"}
        if isinstance(value, dict) else value
      )
      for key, value in self.koipilot_stats.items()
      if not key.startswith("Total") and key.lower() != "unknown"
    }

    if "ResetStats" not in self.koipilot_stats:
      self.koipilot_stats["Disengages"] = 0
      self.koipilot_stats["Engages"] = 0
      self.koipilot_stats["FrogChirps"] = 0
      self.koipilot_stats["FrogSqueaks"] = 0
      self.koipilot_stats["Overrides"] = 0
      self.koipilot_stats["ResetStats"] = True

    self.koipilot_stats.pop("CurrentMonthsKilometers", None)

    params.put("KoiPilotStats", json.dumps(self.koipilot_stats))

    self.drive_added = False
    self.previously_enabled = False

    self.distance_since_override = 0
    self.tracked_time = 0

    self.previous_random_events = set()

    self.personality_map = {key: key.capitalize() for key in log.LongitudinalPersonality.schema.enumerants.keys()}

    self.previous_alert = None
    self.previous_sound = KoiPilotAudibleAlert.none
    self.previous_state = State.disabled

    self.model_name = clean_model_name(koipilot_toggles.model_name)

  def update(self, now, time_validated, sm, koipilot_toggles):
    v_cruise = min(sm["controlsState"].vCruiseCluster, V_CRUISE_MAX) * CV.KPH_TO_MS
    v_ego = max(sm["carState"].vEgo, 0)

    distance_driven = v_ego * DT_MDL
    self.previously_enabled |= sm["controlsState"].enabled or sm["koipilotCarState"].alwaysOnLateralEnabled
    self.tracked_time += DT_MDL

    if sm["controlsState"].alertType not in (self.previous_alert, ""):
      alert_name = sm["controlsState"].alertType.split('/')[0]
      total_events = self.koipilot_stats.get("TotalEvents", {})
      total_events[alert_name] = total_events.get(alert_name, 0) + 1
      self.koipilot_stats["TotalEvents"] = total_events
    self.previous_alert = sm["controlsState"].alertType

    if sm["controlsState"].enabled:
      key = str(round(v_cruise, 2))
      total_cruise_speed_times = self.koipilot_stats.get("CruiseSpeedTimes", {})
      total_cruise_speed_times[key] = total_cruise_speed_times.get(key, 0) + DT_MDL
      self.koipilot_stats["CruiseSpeedTimes"] = total_cruise_speed_times

    self.koipilot_stats["CurrentMonthsMeters"] = self.koipilot_stats.get("CurrentMonthsMeters", 0) + distance_driven

    if self.koipilot_weather.sunrise != 0 and self.koipilot_weather.sunset != 0:
      if self.koipilot_weather.is_daytime:
        self.koipilot_stats["DayTime"] = self.koipilot_stats.get("DayTime", 0) + DT_MDL
      else:
        self.koipilot_stats["NightTime"] = self.koipilot_stats.get("NightTime", 0) + DT_MDL

    if sm["controlsState"].state != self.previous_state:
      if sm["controlsState"].state in ACTIVE_STATES and self.previous_state not in ACTIVE_STATES:
        self.koipilot_stats["Engages"] = self.koipilot_stats.get("Engages", 0) + 1
        if koipilot_toggles.sound_pack == "frog":
          self.koipilot_stats["FrogChirps"] = self.koipilot_stats.get("FrogChirps", 0) + 1

      elif sm["controlsState"].state == State.disabled and self.previous_state in ACTIVE_STATES:
        self.koipilot_stats["Disengages"] = self.koipilot_stats.get("Disengages", 0) + 1
        if koipilot_toggles.sound_pack == "frog":
          self.koipilot_stats["FrogSqueaks"] = self.koipilot_stats.get("FrogSqueaks", 0) + 1

      if sm["controlsState"].state == State.overriding and self.previous_state != State.overriding:
        self.koipilot_stats["Overrides"] = self.koipilot_stats.get("Overrides", 0) + 1

      self.previous_state = sm["controlsState"].state

    if sm["controlsState"].experimentalMode:
      self.koipilot_stats["ExperimentalModeTime"] = self.koipilot_stats.get("ExperimentalModeTime", 0) + DT_MDL

    self.koipilot_stats["KoiPilotMeters"] = self.koipilot_stats.get("KoiPilotMeters", 0) + distance_driven

    if sm["koipilotControlsState"].alertSound != self.previous_sound:
      if sm["koipilotControlsState"].alertSound == KoiPilotAudibleAlert.goat:
        self.koipilot_stats["GoatScreams"] = self.koipilot_stats.get("GoatScreams", 0) + 1

      self.previous_sound = sm["koipilotControlsState"].alertSound

    self.koipilot_stats["MaxAcceleration"] = max(self.koipilot_events.max_acceleration, self.koipilot_stats.get("MaxAcceleration", 0))

    if sm["carControl"].latActive:
      self.koipilot_stats["LateralTime"] = self.koipilot_stats.get("LateralTime", 0) + DT_MDL
    if sm["carControl"].longActive:
      self.koipilot_stats["LongitudinalTime"] = self.koipilot_stats.get("LongitudinalTime", 0) + DT_MDL

      personality_name = self.personality_map.get(str(sm["controlsState"].personality), "unknown")
      total_personality_times = self.koipilot_stats.get("PersonalityTimes", {})
      total_personality_times[personality_name] = total_personality_times.get(personality_name, 0) + DT_MDL
      self.koipilot_stats["PersonalityTimes"] = total_personality_times
    elif sm["koipilotCarState"].alwaysOnLateralEnabled:
      self.koipilot_stats["AOLTime"] = self.koipilot_stats.get("AOLTime", 0) + DT_MDL

    if sm["controlsState"].state in (State.disabled, State.overriding):
      self.distance_since_override = 0
      self.koipilot_stats["OverrideTime"] = self.koipilot_stats.get("OverrideTime", 0) + DT_MDL
    else:
      self.distance_since_override += distance_driven
      self.koipilot_stats["LongestDistanceWithoutOverride"] = max(self.distance_since_override, self.koipilot_stats.get("LongestDistanceWithoutOverride", 0))

    current_random_events = {event for event in self.koipilot_events.events.names if RANDOM_EVENT_START <= event <= RANDOM_EVENT_END}
    if len(current_random_events) > 0:
      new_events = current_random_events - self.previous_random_events
      if new_events:
        total_random_events = self.koipilot_stats.get("RandomEvents", {})
        for event in new_events:
          event_name = KOIPILOT_EVENT_NAME[event]
          total_random_events[event_name] = total_random_events.get(event_name, 0) + 1
        self.koipilot_stats["RandomEvents"] = total_random_events

    self.previous_random_events = current_random_events

    if sm["carState"].standstill:
      self.koipilot_stats["StandstillTime"] = self.koipilot_stats.get("StandstillTime", 0) + DT_MDL
      if self.koipilot_events.stopped_for_light:
        self.koipilot_stats["StopLightTime"] = self.koipilot_stats.get("StopLightTime", 0) + DT_MDL

    weather_api_calls = self.koipilot_stats.get("WeatherAPICalls", {})
    weather_api_calls["2.5"] = weather_api_calls.get("2.5", 0) + self.koipilot_weather.api_25_calls
    weather_api_calls["3.0"] = weather_api_calls.get("3.0", 0) + self.koipilot_weather.api_3_calls
    self.koipilot_stats["WeatherAPICalls"] = weather_api_calls

    self.koipilot_weather.api_25_calls = 0
    self.koipilot_weather.api_3_calls = 0

    suffix = "unknown"
    for category in WEATHER_CATEGORIES.values():
      if any(start <= self.koipilot_weather.weather_id <= end for start, end in category["ranges"]):
        suffix = category["suffix"]
        break

    weather_times = self.koipilot_stats.get("WeatherTimes", {})
    weather_times[suffix] = weather_times.get(suffix, 0) + DT_MDL
    self.koipilot_stats["WeatherTimes"] = weather_times

    if self.tracked_time >= 60 and sm["carState"].standstill and self.previously_enabled:
      if time_validated:
        current_month = now.month
        if current_month != self.koipilot_stats.get("Month"):
          self.koipilot_stats.update({
            "CurrentMonthsMeters": 0,
            "Month": current_month
          })

      self.koipilot_stats["KoiPilotSeconds"] = self.koipilot_stats.get("KoiPilotSeconds", 0) + self.tracked_time

      current_model = self.model_name
      total_model_times = self.koipilot_stats.get("ModelTimes", {})
      total_model_times[current_model] = total_model_times.get(current_model, 0) + self.tracked_time
      self.koipilot_stats["ModelTimes"] = total_model_times

      self.koipilot_stats["TrackedTime"] = self.koipilot_stats.get("TrackedTime", 0) + self.tracked_time

      self.tracked_time = 0

      if not self.drive_added:
        self.koipilot_stats["KoiPilotDrives"] = self.koipilot_stats.get("KoiPilotDrives", 0) + 1
        self.drive_added = True

      params.put_nonblocking("KoiPilotStats", json.dumps(self.koipilot_stats))
