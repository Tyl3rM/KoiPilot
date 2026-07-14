#include "koipilot/ui/koipilot_ui.h"

static void update_state(KoiPilotUIState *fs) {
  KoiPilotUIScene &koipilot_scene = fs->koipilot_scene;

  SubMaster &sm = *(fs->sm);
  sm.update(0);

  if (sm.updated("carState")) {
    const cereal::CarState::Reader &carState = sm["carState"].getCarState();
    koipilot_scene.parked = carState.getGearShifter() == cereal::CarState::GearShifter::PARK;
    koipilot_scene.reverse = carState.getGearShifter() == cereal::CarState::GearShifter::REVERSE;
    koipilot_scene.standstill = carState.getStandstill() && !koipilot_scene.reverse;
  }
  if (sm.updated("controlsState")) {
    const cereal::ControlsState::Reader &controlsState = sm["controlsState"].getControlsState();
    koipilot_scene.enabled = controlsState.getEnabled();
  }
  if (sm.updated("deviceState")) {
    const cereal::DeviceState::Reader &deviceState = sm["deviceState"].getDeviceState();
    koipilot_scene.online = deviceState.getNetworkType() != cereal::DeviceState::NetworkType::NONE;
  }
  if (sm.updated("koipilotCarState")) {
    const cereal::KoiPilotCarState::Reader &koipilotCarState = sm["koipilotCarState"].getKoipilotCarState();
    koipilot_scene.always_on_lateral_active = !koipilot_scene.enabled && koipilotCarState.getAlwaysOnLateralEnabled();
    koipilot_scene.traffic_mode_enabled = koipilotCarState.getTrafficModeEnabled();
  }
  if (sm.updated("koipilotPlan")) {
    const cereal::KoiPilotPlan::Reader &koipilotPlan = sm["koipilotPlan"].getKoipilotPlan();
    koipilot_scene.lane_width_left = koipilotPlan.getLaneWidthLeft();
    koipilot_scene.lane_width_right = koipilotPlan.getLaneWidthRight();
    if (koipilotPlan.getThemeUpdated()) {
      koipilot_scene.koipilot_toggles = QJsonDocument::fromJson(fs->params_memory.get("KoiPilotToggles").c_str()).object();

      update_theme(fs);

      emit fs->themeUpdated();

      fs->params_memory.remove("UseActiveTheme");
    }
    if (koipilotPlan.getTogglesUpdated()) {
      koipilot_scene.koipilot_toggles = QJsonDocument::fromJson(QByteArray::fromStdString(fs->params_memory.get("KoiPilotToggles"))).object();
    }
  }
}

void update_theme(KoiPilotUIState *fs) {
  KoiPilotUIScene &koipilot_scene = fs->koipilot_scene;

  koipilot_scene.use_stock_colors = koipilot_scene.koipilot_toggles.value("color_scheme").toString() == "stock";

  if (!koipilot_scene.use_stock_colors) {
    koipilot_scene.use_stock_colors |= !loadThemeColors("", true).isValid();

    koipilot_scene.lane_lines_color = loadThemeColors("LaneLines");
    koipilot_scene.lead_marker_color = loadThemeColors("LeadMarker");
    koipilot_scene.path_color = loadThemeColors("Path");
    koipilot_scene.path_edges_color = loadThemeColors("PathEdge");
    koipilot_scene.sidebar_color1 = loadThemeColors("Sidebar1");
    koipilot_scene.sidebar_color2 = loadThemeColors("Sidebar2");
    koipilot_scene.sidebar_color3 = loadThemeColors("Sidebar3");
  }
}

KoiPilotUIState::KoiPilotUIState(QObject *parent) : QObject(parent) {
  sm = std::make_unique<SubMaster, const std::initializer_list<const char *>>({
    "carControl", "carState", "controlsState", "deviceState", "koipilotCarState", "koipilotControlsState",
    "koipilotDeviceState", "koipilotNavigation", "koipilotPlan", "koipilotRadarState", "liveDelay",
    "liveParameters", "liveTorqueParameters", "liveTracks", "navInstruction"
  });

  wifi = new WifiManager(this);

  koipilot_scene.koipilot_toggles = QJsonDocument::fromJson(QByteArray::fromStdString(params_memory.get("KoiPilotToggles", true))).object();

  if (koipilot_scene.koipilot_toggles.value("tethering_config").toInt() == 1) {
    wifi->setTetheringEnabled(true);
  }

  update_theme(this);
}

KoiPilotUIState *koipilotUIState() {
  static KoiPilotUIState koipilot_ui_state;
  return &koipilot_ui_state;
}

void KoiPilotUIState::update() {
  update_state(this);

  koipilot_scene.conditional_status = koipilot_scene.enabled ? params_memory.getInt("CEStatus") : 0;
  koipilot_scene.driver_camera_timer = koipilot_scene.reverse && koipilot_toggles.value("driver_camera_in_reverse").toBool() ? koipilot_scene.driver_camera_timer + 1 : 0;
}
