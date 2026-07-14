#!/usr/bin/env python3
import json
import math

import cereal.messaging as messaging

from cereal import log
from openpilot.common.conversions import Conversions as CV
from openpilot.common.filter_simple import FirstOrderFilter
from openpilot.common.realtime import DT_MDL
from openpilot.selfdrive.controls.lib.drive_helpers import V_CRUISE_MAX
from openpilot.selfdrive.controls.lib.longitudinal_mpc_lib.long_mpc import A_CHANGE_COST, DANGER_ZONE_COST, J_EGO_COST, STOP_DISTANCE

from openpilot.koipilot.common.koipilot_utilities import calculate_lane_width, calculate_road_curvature
from openpilot.koipilot.common.koipilot_variables import CRUISING_SPEED, MINIMUM_LATERAL_ACCELERATION, PLANNER_TIME, THRESHOLD, params_memory
from openpilot.koipilot.controls.lib.conditional_experimental_mode import ConditionalExperimentalMode
from openpilot.koipilot.controls.lib.koipilot_acceleration import KoiPilotAcceleration
from openpilot.koipilot.controls.lib.koipilot_events import KoiPilotEvents
from openpilot.koipilot.controls.lib.koipilot_following import KoiPilotFollowing
from openpilot.koipilot.controls.lib.koipilot_vcruise import KoiPilotVCruise
from openpilot.koipilot.controls.lib.weather_checker import WeatherChecker

class KoiPilotPlanner:
  def __init__(self, error_log, ThemeManager):
    self.cem = ConditionalExperimentalMode(self)
    self.koipilot_acceleration = KoiPilotAcceleration(self)
    self.koipilot_events = KoiPilotEvents(self, error_log, ThemeManager)
    self.koipilot_following = KoiPilotFollowing(self)
    self.koipilot_vcruise = KoiPilotVCruise(self)
    self.koipilot_weather = WeatherChecker()

    self.tracking_lead_filter = FirstOrderFilter(0, 0.5, DT_MDL)

    self.driving_in_curve = False
    self.lateral_check = False
    self.model_stopped = False
    self.road_curvature_detected = False
    self.slower_lead = False
    self.tracking_lead = False

    self.lane_width_left = 0
    self.lane_width_right = 0
    self.lateral_acceleration = 0
    self.model_length = 0
    self.road_curvature = 0
    self.time_to_curve = 0
    self.v_cruise = 0

  def update(self, now, time_validated, sm, koipilot_toggles):
    self.lead_one = sm["radarState"].leadOne

    v_cruise = min(sm["controlsState"].vCruise, V_CRUISE_MAX) * CV.KPH_TO_MS
    v_ego = max(sm["carState"].vEgo, 0)

    if sm["controlsState"].enabled:
      self.koipilot_acceleration.update(v_ego, sm, koipilot_toggles)
    else:
      self.koipilot_acceleration.max_accel = 0
      self.koipilot_acceleration.min_accel = 0

    if sm["controlsState"].enabled and koipilot_toggles.conditional_experimental_mode:
      self.cem.update(v_ego, sm, koipilot_toggles)
    else:
      self.cem.curve_detected = False
      self.cem.stop_sign_and_light(v_ego, sm, PLANNER_TIME - 2)

    self.driving_in_curve = abs(self.lateral_acceleration) >= MINIMUM_LATERAL_ACCELERATION

    self.koipilot_events.update(v_cruise, sm, koipilot_toggles)

    self.koipilot_following.update(v_ego, sm, koipilot_toggles)

    localizer_valid = (sm["liveLocationKalman"].status == log.LiveLocationKalman.Status.valid) and sm["liveLocationKalman"].positionGeodetic.valid
    if sm["liveLocationKalman"].gpsOK and localizer_valid:
      gps_position = {
        "latitude": sm["liveLocationKalman"].positionGeodetic.value[0],
        "longitude": sm["liveLocationKalman"].positionGeodetic.value[1],
        "bearing": math.degrees(sm["liveLocationKalman"].calibratedOrientationNED.value[2])
      }

      params_memory.put("LastGPSPosition", json.dumps(gps_position))
    else:
      gps_position = None

      params_memory.remove("LastGPSPosition")

    check_lane_width = koipilot_toggles.adjacent_paths or koipilot_toggles.adjacent_path_metrics or koipilot_toggles.blind_spot_path or koipilot_toggles.lane_detection
    if check_lane_width and v_ego >= koipilot_toggles.minimum_lane_change_speed:
      self.lane_width_left = calculate_lane_width(sm["modelV2"].laneLines[0], sm["modelV2"].laneLines[1], sm["modelV2"].roadEdges[0])
      self.lane_width_right = calculate_lane_width(sm["modelV2"].laneLines[3], sm["modelV2"].laneLines[2], sm["modelV2"].roadEdges[1])
    else:
      self.lane_width_left = 0
      self.lane_width_right = 0

    self.lateral_acceleration = v_ego**2 * sm["controlsState"].curvature

    self.lateral_check = v_ego >= koipilot_toggles.pause_lateral_below_speed
    self.lateral_check |= not (sm["carState"].leftBlinker or sm["carState"].rightBlinker) and koipilot_toggles.pause_lateral_below_signal
    self.lateral_check |= sm["carState"].standstill

    self.model_length = sm["modelV2"].position.x[-1]

    self.model_stopped = self.model_length < CRUISING_SPEED * PLANNER_TIME
    self.model_stopped |= self.koipilot_vcruise.forcing_stop

    self.road_curvature, self.time_to_curve = calculate_road_curvature(sm["modelV2"])

    self.road_curvature_detected = (1 / abs(self.road_curvature))**0.5 < v_ego > CRUISING_SPEED and not (sm["carState"].leftBlinker or sm["carState"].rightBlinker)

    if not sm["carState"].standstill:
      self.tracking_lead = self.update_lead_status()

    self.v_cruise = self.koipilot_vcruise.update(gps_position, now, time_validated, v_cruise, v_ego, sm, koipilot_toggles)

    if gps_position and time_validated and koipilot_toggles.weather_presets:
      self.koipilot_weather.update_weather(gps_position, now, koipilot_toggles)
    else:
      self.koipilot_weather.weather_id = 0

  def update_lead_status(self):
    closing_lead = self.lead_one.status
    closing_lead &= self.lead_one.vRel < 0
    closing_lead &= self.lead_one.dRel + (self.lead_one.vRel * PLANNER_TIME) < self.model_length + STOP_DISTANCE

    following_lead = self.lead_one.status
    following_lead &= self.lead_one.dRel < self.model_length + STOP_DISTANCE

    self.tracking_lead_filter.update(following_lead)
    return closing_lead or self.tracking_lead_filter.x >= THRESHOLD

  def publish(self, theme_updated, toggles_updated, sm, pm, koipilot_toggles):
    koipilot_plan_send = messaging.new_message("koipilotPlan")
    koipilot_plan_send.valid = sm.all_checks(service_list=["carState", "controlsState"])
    koipilotPlan = koipilot_plan_send.koipilotPlan

    koipilotPlan.accelerationJerk = A_CHANGE_COST * self.koipilot_following.acceleration_jerk
    koipilotPlan.accelerationJerkStock = A_CHANGE_COST * self.koipilot_following.acceleration_jerk
    koipilotPlan.dangerJerk = DANGER_ZONE_COST * self.koipilot_following.danger_jerk
    koipilotPlan.speedJerk = J_EGO_COST * self.koipilot_following.speed_jerk
    koipilotPlan.speedJerkStock = J_EGO_COST * self.koipilot_following.speed_jerk
    koipilotPlan.tFollow = self.koipilot_following.t_follow

    koipilotPlan.cscControllingSpeed = self.koipilot_vcruise.csc_controlling_speed
    koipilotPlan.cscSpeed = self.koipilot_vcruise.csc_target
    koipilotPlan.cscTraining = self.koipilot_vcruise.csc.enable_training

    koipilotPlan.desiredFollowDistance = self.koipilot_following.desired_follow_distance

    koipilotPlan.experimentalMode = self.cem.experimental_mode or self.koipilot_vcruise.slc.experimental_mode

    koipilotPlan.forcingStop = self.koipilot_vcruise.forcing_stop
    koipilotPlan.forcingStopLength = self.koipilot_vcruise.tracked_model_length

    koipilotPlan.koipilotEvents = self.koipilot_events.events.to_msg()

    koipilotPlan.increasedStoppedDistance = koipilot_toggles.increase_stopped_distance if not sm["koipilotCarState"].trafficModeEnabled else 0
    if self.koipilot_weather.weather_id != 0 and not sm["koipilotCarState"].trafficModeEnabled:
      koipilotPlan.increasedStoppedDistance += self.koipilot_weather.increase_stopped_distance

    koipilotPlan.laneWidthLeft = self.lane_width_left
    koipilotPlan.laneWidthRight = self.lane_width_right

    koipilotPlan.lateralCheck = self.lateral_check

    koipilotPlan.maxAcceleration = self.koipilot_acceleration.max_accel
    koipilotPlan.minAcceleration = self.koipilot_acceleration.min_accel

    koipilotPlan.redLight = self.cem.stop_light_detected

    koipilotPlan.roadCurvature = self.road_curvature

    koipilotPlan.slcMapSpeedLimit = self.koipilot_vcruise.slc.map_speed_limit
    koipilotPlan.slcMapboxSpeedLimit = self.koipilot_vcruise.slc.mapbox_limit
    koipilotPlan.slcNextSpeedLimit = self.koipilot_vcruise.slc.next_speed_limit
    koipilotPlan.slcOverriddenSpeed = self.koipilot_vcruise.slc.overridden_speed
    koipilotPlan.slcSpeedLimit = self.koipilot_vcruise.slc_target
    koipilotPlan.slcSpeedLimitOffset = self.koipilot_vcruise.slc_offset
    koipilotPlan.slcSpeedLimitSource = self.koipilot_vcruise.slc.source
    koipilotPlan.speedLimitChanged = self.koipilot_vcruise.slc.speed_limit_changed_timer > DT_MDL
    koipilotPlan.unconfirmedSlcSpeedLimit = self.koipilot_vcruise.slc.unconfirmed_speed_limit

    koipilotPlan.themeUpdated = theme_updated or params_memory.get_bool("UseActiveTheme")

    koipilotPlan.togglesUpdated = toggles_updated

    koipilotPlan.trackingLead = self.tracking_lead

    koipilotPlan.vCruise = self.v_cruise

    koipilotPlan.weatherDaytime = self.koipilot_weather.is_daytime
    koipilotPlan.weatherId = self.koipilot_weather.weather_id

    pm.send("koipilotPlan", koipilot_plan_send)
