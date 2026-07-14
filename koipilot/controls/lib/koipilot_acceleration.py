#!/usr/bin/env python3
import numpy as np

from openpilot.selfdrive.controls.lib.longitudinal_planner import ACCEL_MIN, get_max_accel

from openpilot.koipilot.common.koipilot_variables import CITY_SPEED_LIMIT

A_CRUISE_MIN_ECO =      ACCEL_MIN / 2
A_CRUISE_MIN_ECO_PLUS = ACCEL_MIN / 4

                  # MPH = [0.0,  11,  22,  34,  45,  56,  89]
A_CRUISE_MAX_BP_CUSTOM =  [0.0,  5., 10., 15., 20., 25., 40.]
A_CRUISE_MAX_VALS_ECO =   [2.0, 1.5, 1.0, 0.8, 0.6, 0.4, 0.2]
A_CRUISE_MAX_VALS_SPORT = [3.0, 2.5, 2.0, 1.5, 1.0, 0.8, 0.6]

def get_max_accel_eco(v_ego):
  return float(np.interp(v_ego, A_CRUISE_MAX_BP_CUSTOM, A_CRUISE_MAX_VALS_ECO))

def get_max_accel_sport(v_ego):
  return float(np.interp(v_ego, A_CRUISE_MAX_BP_CUSTOM, A_CRUISE_MAX_VALS_SPORT))

def get_max_accel_low_speeds(max_accel, v_cruise):
  return float(np.interp(v_cruise, [0., CITY_SPEED_LIMIT / 2, CITY_SPEED_LIMIT], [max_accel / 4, max_accel / 2, max_accel]))

def get_max_accel_ramp_off(max_accel, v_cruise, v_ego):
  return float(np.interp(v_cruise - v_ego, [0., 1., 5.], [0., 0.5, max_accel]))

def get_max_allowed_accel(v_ego):
  return float(np.interp(v_ego, [0., 5., 20.], [4.0, 4.0, 2.0]))  # ISO 15622:2018

class KoiPilotAcceleration:
  def __init__(self, KoiPilotPlanner):
    self.koipilot_planner = KoiPilotPlanner

    self.max_accel = 0
    self.min_accel = 0

  def update(self, v_ego, sm, koipilot_toggles):
    eco_gear = sm["koipilotCarState"].ecoGear
    sport_gear = sm["koipilotCarState"].sportGear

    if (eco_gear or sport_gear) and koipilot_toggles.map_acceleration:
      if eco_gear:
        self.max_accel = get_max_accel_eco(v_ego)
      else:
        if koipilot_toggles.acceleration_profile == 2:
          self.max_accel = get_max_accel_sport(v_ego)
        else:
          self.max_accel = get_max_allowed_accel(v_ego)
    else:
      if koipilot_toggles.acceleration_profile == 1:
        self.max_accel = get_max_accel_eco(v_ego)
      elif koipilot_toggles.acceleration_profile == 2:
        self.max_accel = get_max_accel_sport(v_ego)
      elif koipilot_toggles.acceleration_profile == 3:
        self.max_accel = get_max_allowed_accel(v_ego)
      else:
        self.max_accel = get_max_accel(v_ego)

    if koipilot_toggles.human_acceleration:
      self.max_accel = min(get_max_accel_low_speeds(self.max_accel, self.koipilot_planner.v_cruise), self.max_accel)
      self.max_accel = min(get_max_accel_ramp_off(self.max_accel, self.koipilot_planner.v_cruise, v_ego), self.max_accel)

    if self.koipilot_planner.koipilot_weather.weather_id != 0:
      self.max_accel -= self.max_accel * self.koipilot_planner.koipilot_weather.reduce_acceleration

    if self.koipilot_planner.tracking_lead:
      self.min_accel = ACCEL_MIN
    elif sm["koipilotCarState"].forceCoast:
      self.min_accel = A_CRUISE_MIN_ECO
    elif (eco_gear or sport_gear) and koipilot_toggles.map_deceleration:
      if eco_gear:
        self.min_accel = A_CRUISE_MIN_ECO
      else:
        self.min_accel = A_CRUISE_MIN_ECO_PLUS
    else:
      if koipilot_toggles.deceleration_profile == 1:
        self.min_accel = A_CRUISE_MIN_ECO
      elif koipilot_toggles.deceleration_profile == 2:
        self.min_accel = A_CRUISE_MIN_ECO_PLUS
      else:
        self.min_accel = ACCEL_MIN
