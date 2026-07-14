#!/usr/bin/env python3
import numpy as np

from openpilot.selfdrive.controls.lib.longitudinal_mpc_lib.long_mpc import COMFORT_BRAKE, STOP_DISTANCE, desired_follow_distance, get_jerk_factor, get_T_FOLLOW

from openpilot.koipilot.common.koipilot_variables import CITY_SPEED_LIMIT, CRUISING_SPEED, MAX_T_FOLLOW

TRAFFIC_JERK_BP = [0.0, CITY_SPEED_LIMIT]
TRAFFIC_ACCELERATION_JERK = [0.50, 0.50]
TRAFFIC_DANGER_JERK =       [0.50, 0.50]
TRAFFIC_SPEED_JERK =        [0.50, 0.50]

TRAFFIC_FOLLOW_BP = [0.0,  CRUISING_SPEED]
TRAFFIC_FOLLOW =    [0.50, 1.00]

class KoiPilotFollowing:
  def __init__(self, KoiPilotPlanner):
    self.koipilot_planner = KoiPilotPlanner

    self.following_lead = False

    self.acceleration_jerk = 0
    self.danger_jerk = 0
    self.desired_follow_distance = 0
    self.speed_jerk = 0
    self.t_follow = 0

  def update(self, v_ego, sm, koipilot_toggles):
    if sm["controlsState"].enabled and sm["koipilotCarState"].trafficModeEnabled:
      self.acceleration_jerk = float(np.interp(v_ego, TRAFFIC_JERK_BP, TRAFFIC_ACCELERATION_JERK))
      self.danger_jerk = float(np.interp(v_ego, TRAFFIC_JERK_BP, TRAFFIC_DANGER_JERK))
      self.speed_jerk = float(np.interp(v_ego, TRAFFIC_JERK_BP, TRAFFIC_SPEED_JERK))
      self.t_follow = float(np.interp(v_ego, TRAFFIC_FOLLOW_BP, TRAFFIC_FOLLOW))
    elif sm["controlsState"].enabled:
      if sm["carState"].aEgo >= 0:
        self.acceleration_jerk, self.danger_jerk, self.speed_jerk = get_jerk_factor(
          koipilot_toggles.aggressive_jerk_acceleration, koipilot_toggles.aggressive_jerk_danger, koipilot_toggles.aggressive_jerk_speed,
          koipilot_toggles.standard_jerk_acceleration, koipilot_toggles.standard_jerk_danger, koipilot_toggles.standard_jerk_speed,
          koipilot_toggles.relaxed_jerk_acceleration, koipilot_toggles.relaxed_jerk_danger, koipilot_toggles.relaxed_jerk_speed,
          koipilot_toggles.custom_personalities, sm["controlsState"].personality
        )
      else:
        self.acceleration_jerk, self.danger_jerk, self.speed_jerk = get_jerk_factor(
          koipilot_toggles.aggressive_jerk_deceleration, koipilot_toggles.aggressive_jerk_danger, koipilot_toggles.aggressive_jerk_speed_decrease,
          koipilot_toggles.standard_jerk_deceleration, koipilot_toggles.standard_jerk_danger, koipilot_toggles.standard_jerk_speed_decrease,
          koipilot_toggles.relaxed_jerk_deceleration, koipilot_toggles.relaxed_jerk_danger, koipilot_toggles.relaxed_jerk_speed_decrease,
          koipilot_toggles.custom_personalities, sm["controlsState"].personality
        )

      self.t_follow = get_T_FOLLOW(
        koipilot_toggles.aggressive_follow,
        koipilot_toggles.standard_follow,
        koipilot_toggles.relaxed_follow,
        koipilot_toggles.custom_personalities, sm["controlsState"].personality
      )
    else:
      self.acceleration_jerk = 0
      self.danger_jerk = 0
      self.speed_jerk = 0
      self.t_follow = 0

    self.following_lead = self.koipilot_planner.tracking_lead and self.koipilot_planner.lead_one.dRel < (self.t_follow * 2) * v_ego

    if self.koipilot_planner.koipilot_weather.weather_id != 0:
      self.t_follow = min(self.t_follow + self.koipilot_planner.koipilot_weather.increase_following_distance, MAX_T_FOLLOW)

    if sm["controlsState"].enabled and self.koipilot_planner.tracking_lead:
      if not sm["koipilotCarState"].trafficModeEnabled and koipilot_toggles.human_following and koipilot_toggles.has_radar and koipilot_toggles.model_version != "v9":
        self.update_follow_values(self.koipilot_planner.lead_one.dRel, v_ego, self.koipilot_planner.lead_one.vLead, koipilot_toggles)
      self.desired_follow_distance = int(desired_follow_distance(v_ego, self.koipilot_planner.lead_one.vLead, self.t_follow))
    else:
      self.desired_follow_distance = 0

  def update_follow_values(self, lead_distance, v_ego, v_lead, koipilot_toggles):
    # Offset by FrogAi for KoiPilot for a more natural approach to a faster lead
    if v_lead > v_ego:
      distance_factor = max(lead_distance - (v_ego * self.t_follow), 1)
      accelerating_offset = float(np.clip(STOP_DISTANCE - v_ego, 1, distance_factor))

      self.acceleration_jerk /= accelerating_offset
      self.speed_jerk /= accelerating_offset
      self.t_follow /= accelerating_offset

    # Offset by FrogAi for KoiPilot for a more natural approach to a slower lead
    if v_lead < v_ego:
      distance_factor = max(lead_distance - (v_lead * self.t_follow), 1)
      braking_offset = float(np.clip(min(v_ego - v_lead, v_lead) - COMFORT_BRAKE, 1, distance_factor))

      if lead_distance >= 100:
        far_lead_offset = max(lead_distance - (v_ego * self.t_follow) - STOP_DISTANCE, 0)
        braking_offset += far_lead_offset

      self.t_follow /= braking_offset
