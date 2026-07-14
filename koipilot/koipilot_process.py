#!/usr/bin/env python3
import datetime
import json
import time

from cereal import messaging
from openpilot.common.realtime import DT_MDL, Priority, Ratekeeper, config_realtime_process
from openpilot.common.time import system_time_valid

from openpilot.koipilot.assets.model_manager import MODEL_DOWNLOAD_ALL_PARAM, MODEL_DOWNLOAD_PARAM, ModelManager
from openpilot.koipilot.assets.theme_manager import THEME_COMPONENT_PARAMS, ThemeManager
from openpilot.koipilot.common.koipilot_functions import backup_toggles
from openpilot.koipilot.common.koipilot_utilities import capture_report, flash_panda, is_url_pingable, lock_doors, run_thread_with_lock, update_maps, update_openpilot
from openpilot.koipilot.common.koipilot_variables import ERROR_LOGS_PATH, KoiPilotVariables, get_koipilot_toggles, params, params_cache, params_memory
from openpilot.koipilot.controls.koipilot_planner import KoiPilotPlanner
from openpilot.koipilot.system.koipilot_stats import send_stats
from openpilot.koipilot.system.koipilot_tracking import KoiPilotTracking

ASSET_CHECK_RATE = (1 / DT_MDL)

def assets_checks(model_manager, theme_manager, koipilot_toggles):
  if params_memory.get_bool(MODEL_DOWNLOAD_ALL_PARAM):
    run_thread_with_lock("download_all_models", model_manager.download_all_models)
  else:
    model_to_download = params_memory.get(MODEL_DOWNLOAD_PARAM, encoding="utf-8")
    if model_to_download:
      run_thread_with_lock("download_model", model_manager.download_model, (model_to_download,))

  if params_memory.get_bool("FlashPanda"):
    run_thread_with_lock("flash_panda", flash_panda)

  report_data = json.loads(params_memory.get("IssueReported", encoding="utf-8") or "{}")
  if report_data:
    capture_report(report_data["DiscordUser"], report_data["Issue"], vars(koipilot_toggles))
    params_memory.remove("IssueReported")

  for asset_type, asset_param in THEME_COMPONENT_PARAMS.items():
    asset_to_download = params_memory.get(asset_param, encoding="utf-8")
    if asset_to_download:
      run_thread_with_lock("download_theme", theme_manager.download_theme, (asset_type, asset_to_download, asset_param, koipilot_toggles))

def update_checks(model_manager, now, theme_manager, koipilot_toggles, boot_run=False):
  while not (is_url_pingable("https://github.com") or is_url_pingable("https://gitlab.com")):
    time.sleep(60)

  model_manager.update_models(boot_run)
  theme_manager.update_themes(koipilot_toggles, boot_run)

  run_thread_with_lock("update_maps", update_maps, (now,))

  if koipilot_toggles.automatic_updates:
    run_thread_with_lock("update_openpilot", update_openpilot)

  time.sleep(1)

def koipilot_thread():
  rate_keeper = Ratekeeper(1 / DT_MDL, None)

  config_realtime_process(5, Priority.CTRL_LOW)

  koipilot_toggles = get_koipilot_toggles()

  error_log = ERROR_LOGS_PATH / "error.txt"
  if error_log.is_file():
    error_log.unlink()

  koipilot_variables = KoiPilotVariables()
  model_manager = ModelManager()
  theme_manager = ThemeManager()

  toggles_last_updated = datetime.datetime.now(datetime.timezone.utc)

  pm = messaging.PubMaster(["koipilotPlan"])
  sm = messaging.SubMaster(["carControl", "carState", "controlsState", "deviceState", "driverMonitoringState",
                            "liveLocationKalman", "liveParameters", "managerState", "modelV2", "onroadEvents",
                            "pandaStates", "radarState", "koipilotCarState", "koipilotControlsState",
                            "koipilotModelV2", "koipilotNavigation", "koipilotOnroadEvents"],
                            poll="modelV2", ignore_avg_freq=["koipilotRadarState"])

  run_update_checks = False
  started_previously = False
  time_validated = False
  toggles_updated = False

  while True:
    sm.update()

    now = datetime.datetime.now(datetime.timezone.utc)

    started = sm["deviceState"].started

    if not started and started_previously:
      run_update_checks = True

      koipilot_variables.update(theme_manager.holiday_theme, started)
      koipilot_toggles = get_koipilot_toggles()

      if koipilot_toggles.lock_doors_timer:
        run_thread_with_lock("lock_doors", lock_doors, (koipilot_toggles.lock_doors_timer, sm), report=False)

      if koipilot_toggles.random_themes:
        theme_manager.update_active_theme(time_validated, koipilot_toggles, randomize_theme=True)

      if time_validated:
        send_stats(json.loads(params.get("LastGPSPosition") or "{}"), params, koipilot_toggles)

    elif started and not started_previously:
      if error_log.is_file():
        error_log.unlink()

      koipilot_planner = KoiPilotPlanner(error_log, theme_manager)
      koipilot_tracking = KoiPilotTracking(koipilot_planner, koipilot_toggles)

    if started and sm.updated["modelV2"]:
      koipilot_planner.update(now, time_validated, sm, koipilot_toggles)
      koipilot_planner.publish(theme_manager.theme_updated, toggles_updated, sm, pm, koipilot_toggles)

      koipilot_tracking.update(now, time_validated, sm, koipilot_toggles)
    elif not started:
      koipilot_plan_send = messaging.new_message("koipilotPlan")
      koipilot_plan_send.koipilotPlan.themeUpdated = theme_manager.theme_updated or params_memory.get_bool("UseActiveTheme")
      koipilot_plan_send.koipilotPlan.togglesUpdated = toggles_updated
      pm.send("koipilotPlan", koipilot_plan_send)

    started_previously = started

    if rate_keeper.frame % ASSET_CHECK_RATE == 0:
      assets_checks(model_manager, theme_manager, koipilot_toggles)

    if params_memory.get_bool("KoiPilotTogglesUpdated") or theme_manager.theme_updated:
      previous_holiday_themes = koipilot_toggles.holiday_themes
      previous_random_themes = koipilot_toggles.random_themes

      koipilot_variables.update(theme_manager.holiday_theme, started)
      koipilot_toggles = get_koipilot_toggles()

      randomize_theme = koipilot_toggles.holiday_themes != previous_holiday_themes
      randomize_theme |= koipilot_toggles.random_themes != previous_random_themes

      theme_manager.theme_updated = False
      theme_manager.update_active_theme(time_validated, koipilot_toggles, randomize_theme=randomize_theme)

      if time_validated:
        run_thread_with_lock("backup_toggles", backup_toggles, (params_cache,), report=False)

      toggles_last_updated = now

    toggles_updated = (now - toggles_last_updated).total_seconds() <= 1

    run_update_checks |= params_memory.get_bool("ManualUpdateInitiated")
    run_update_checks |= now.second == 0 and (now.minute % 60 == 0 or (now.minute % 5 == 0 and koipilot_toggles.frogs_go_moo))
    run_update_checks &= time_validated

    if run_update_checks:
      theme_manager.update_active_theme(time_validated, koipilot_toggles)
      run_thread_with_lock("update_checks", update_checks, (model_manager, now, theme_manager, koipilot_toggles))

      run_update_checks = False
    elif not time_validated:
      time_validated = system_time_valid()
      if not time_validated:
        continue

      theme_manager.update_active_theme(time_validated, koipilot_toggles)
      run_thread_with_lock("update_checks", update_checks, (model_manager, now, theme_manager, koipilot_toggles, True))

    rate_keeper.keep_time()

def main():
  koipilot_thread()

if __name__ == "__main__":
  main()
