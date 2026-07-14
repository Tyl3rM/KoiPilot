#include "koipilot/ui/qt/offroad/data_settings.h"
#include "koipilot/ui/qt/offroad/device_settings.h"
#include "koipilot/ui/qt/offroad/koipilot_settings.h"
#include "koipilot/ui/qt/offroad/lateral_settings.h"
#include "koipilot/ui/qt/offroad/longitudinal_settings.h"
#include "koipilot/ui/qt/offroad/maps_settings.h"
#include "koipilot/ui/qt/offroad/model_settings.h"
#include "koipilot/ui/qt/offroad/navigation_settings.h"
#include "koipilot/ui/qt/offroad/sounds_settings.h"
#include "koipilot/ui/qt/offroad/theme_settings.h"
#include "koipilot/ui/qt/offroad/utilities.h"
#include "koipilot/ui/qt/offroad/vehicle_settings.h"
#include "koipilot/ui/qt/offroad/visual_settings.h"
#include "koipilot/ui/qt/offroad/wheel_settings.h"

bool nnffLogFileExists(const QString &carFingerprint) {
  static QStringList files;
  static QMap<QString, QString> substitutes;

  if (files.isEmpty()) {
    QFileInfoList fileInfoList = QDir(QStringLiteral("../../koipilot/assets/nnff_models")).entryInfoList(QDir::Files | QDir::NoDotAndDotDot);
    for (const QFileInfo &fileInfo : fileInfoList) {
      files.append(fileInfo.completeBaseName());
    }

    QFile sub_file(QStringLiteral("../../selfdrive/car/torque_data/substitute.toml"));
    if (sub_file.open(QIODevice::ReadOnly)) {
      QTextStream in(&sub_file);
      while (!in.atEnd()) {
        QString line = in.readLine().trimmed();
        if (line.startsWith("#") || line.startsWith("legend") || !line.contains("=")) {
          continue;
        }

        QStringList parts = line.split("=");
        if (parts.size() == 2) {
          QString key = parts[0].trimmed().remove('"');
          QString value = parts[1].trimmed().remove('"');
          if (!key.isEmpty() && !value.isEmpty()) {
            substitutes[key] = value;
          }
        }
      }
    }
  }

  QStringList fingerprintsToCheck;
  fingerprintsToCheck.append(carFingerprint);
  if (substitutes.contains(carFingerprint)) {
    fingerprintsToCheck.append(substitutes.value(carFingerprint));
  }

  for (const QString &fingerprint : fingerprintsToCheck) {
    for (const QString &file : files) {
      if (file.startsWith(fingerprint)) {
        std::cout << "NNFF model found for fingerprint: " << fingerprint.toStdString() << std::endl;
        return true;
      }
    }
  }

  return false;
}

void KoiPilotSettingsWindow::createPanelButtons(KoiPilotListWidget *list) {
  KoiPilotDataPanel *koipilotDataPanel = new KoiPilotDataPanel(this);
  KoiPilotDevicePanel *koipilotDevicePanel = new KoiPilotDevicePanel(this);
  KoiPilotLateralPanel *koipilotLateralPanel = new KoiPilotLateralPanel(this);
  KoiPilotLongitudinalPanel *koipilotLongitudinalPanel = new KoiPilotLongitudinalPanel(this);
  KoiPilotMapsPanel *koipilotMapsPanel = new KoiPilotMapsPanel(this);
  KoiPilotModelPanel *koipilotModelPanel = new KoiPilotModelPanel(this);
  KoiPilotNavigationPanel *koipilotNavigationPanel = new KoiPilotNavigationPanel(this);
  KoiPilotSoundsPanel *koipilotSoundsPanel = new KoiPilotSoundsPanel(this);
  KoiPilotThemesPanel *koipilotThemesPanel = new KoiPilotThemesPanel(this);
  KoiPilotVehiclesPanel *koipilotVehiclesPanel = new KoiPilotVehiclesPanel(this);
  KoiPilotVisualsPanel *koipilotVisualsPanel = new KoiPilotVisualsPanel(this);
  KoiPilotWheelPanel *koipilotWheelPanel = new KoiPilotWheelPanel(this);

  std::vector<std::vector<std::tuple<QString, QWidget*>>> panelButtons = {
    {{tr("MANAGE"), koipilotSoundsPanel}},
    {{tr("DRIVING MODEL"), koipilotModelPanel}, {tr("GAS / BRAKE"), koipilotLongitudinalPanel}, {tr("STEERING"), koipilotLateralPanel}},
    {{tr("MAP DATA"), koipilotMapsPanel}, {tr("NAVIGATION"), koipilotNavigationPanel}},
    {{tr("DATA"), koipilotDataPanel}, {tr("DEVICE CONTROLS"), koipilotDevicePanel}, {tr("UTILITIES"), new KoiPilotUtilitiesPanel(this)}},
    {{tr("APPEARANCE"), koipilotVisualsPanel}, {tr("THEME"), koipilotThemesPanel}},
    {{tr("VEHICLE SETTINGS"), koipilotVehiclesPanel}, {tr("WHEEL CONTROLS"), koipilotWheelPanel}}
  };

  std::vector<std::tuple<QString, QString, QString>> panelInfo = {
    {tr("Alerts and Sounds"), tr("<b>Adjust alert volumes and enable custom notifications.</b>"), "../../koipilot/assets/toggle_icons/icon_sound.png"},
    {tr("Driving Controls"), tr("<b>Fine-tune custom KoiPilot acceleration, braking, and steering controls.</b>"), "../../koipilot/assets/toggle_icons/icon_steering.png"},
    {tr("Navigation"), tr("<b>Download map data for the \"Speed Limit Controller\" and configure \"Navigate on openpilot\" (NOO).</b>"), "../../koipilot/assets/toggle_icons/icon_map.png"},
    {tr("System Settings"), tr("<b>Manage backups, device settings, screen options, storage, and tools to keep KoiPilot running smoothly.</b>"), "../../koipilot/assets/toggle_icons/icon_system.png"},
    {tr("Theme and Appearance"), tr("<b>Customize the look of the driving screen and interface, including themes!</b>"), "../../koipilot/assets/toggle_icons/icon_display.png"},
    {tr("Vehicle Settings"), tr("<b>Configure car-specific options and steering wheel button mappings.</b>"), "../../koipilot/assets/toggle_icons/icon_vehicle.png"}
  };

  for (size_t i = 0; i < panelInfo.size(); ++i) {
    const QString &title = std::get<0>(panelInfo[i]);
    const QString &description = std::get<1>(panelInfo[i]);
    const QString &icon = std::get<2>(panelInfo[i]);

    const std::vector<std::tuple<QString, QWidget*>> &widgetLabels = panelButtons[i];

    std::vector<QString> labels;
    std::vector<QWidget*> widgets;

    for (size_t j = 0; j < widgetLabels.size(); ++j) {
      labels.push_back(std::get<0>(widgetLabels[j]));

      QWidget *panel = std::get<1>(widgetLabels[j]);
      panel->setContentsMargins(50, 25, 50, 25);

      ScrollView *panelFrame = new ScrollView(panel, this);
      mainLayout->addWidget(panelFrame);
      widgets.push_back(panelFrame);
    }

    KoiPilotButtonsControl *panelButton = new KoiPilotButtonsControl(title, description, icon, labels);
    if (title == tr("Alerts and Sounds")) soundPanelButtons = panelButton;
    if (title == tr("Driving Controls")) drivingPanelButtons = panelButton;
    if (title == tr("Navigation")) navigationPanelButtons = panelButton;
    if (title == tr("System Settings")) systemPanelButtons = panelButton;
    if (title == tr("Theme and Appearance")) themePanelButtons = panelButton;
    if (title == tr("Vehicle Settings")) vehiclePanelButtons = panelButton;

    if (forceOpenDescriptions) {
      panelButton->showDescription();
    }

    QObject::connect(panelButton, &KoiPilotButtonsControl::buttonClicked, [widgets, this](int id) {
      mainLayout->setCurrentWidget(widgets[id]);

      panelOpen = true;

      openPanel();
    });

    list->addItem(panelButton);
  }

  QObject::connect(koipilotDataPanel, &KoiPilotDataPanel::openSubPanel, this, &KoiPilotSettingsWindow::openSubPanel);
  QObject::connect(koipilotDevicePanel, &KoiPilotDevicePanel::openSubPanel, this, &KoiPilotSettingsWindow::openSubPanel);
  QObject::connect(koipilotLateralPanel, &KoiPilotLateralPanel::openSubPanel, this, &KoiPilotSettingsWindow::openSubPanel);
  QObject::connect(koipilotLongitudinalPanel, &KoiPilotLongitudinalPanel::openSubPanel, this, &KoiPilotSettingsWindow::openSubPanel);
  QObject::connect(koipilotLongitudinalPanel, &KoiPilotLongitudinalPanel::openSubSubPanel, this, &KoiPilotSettingsWindow::openSubSubPanel);
  QObject::connect(koipilotLongitudinalPanel, &KoiPilotLongitudinalPanel::openSubSubSubPanel, this, &KoiPilotSettingsWindow::openSubSubSubPanel);
  QObject::connect(koipilotMapsPanel, &KoiPilotMapsPanel::openSubPanel, this, &KoiPilotSettingsWindow::openSubPanel);
  QObject::connect(koipilotModelPanel, &KoiPilotModelPanel::openSubPanel, this, &KoiPilotSettingsWindow::openSubPanel);
  QObject::connect(koipilotNavigationPanel, &KoiPilotNavigationPanel::closeSubPanel, this, &KoiPilotSettingsWindow::closeSubPanel);
  QObject::connect(koipilotNavigationPanel, &KoiPilotNavigationPanel::openSubPanel, this, &KoiPilotSettingsWindow::openSubPanel);
  QObject::connect(koipilotSoundsPanel, &KoiPilotSoundsPanel::openSubPanel, this, &KoiPilotSettingsWindow::openSubPanel);
  QObject::connect(koipilotThemesPanel, &KoiPilotThemesPanel::openSubPanel, this, &KoiPilotSettingsWindow::openSubPanel);
  QObject::connect(koipilotVehiclesPanel, &KoiPilotVehiclesPanel::openSubPanel, this, &KoiPilotSettingsWindow::openSubPanel);
  QObject::connect(koipilotVisualsPanel, &KoiPilotVisualsPanel::openSubPanel, this, &KoiPilotSettingsWindow::openSubPanel);
  QObject::connect(koipilotVisualsPanel, &KoiPilotVisualsPanel::openSubSubPanel, this, &KoiPilotSettingsWindow::openSubSubPanel);
}

KoiPilotSettingsWindow::KoiPilotSettingsWindow(SettingsWindow *parent) : QFrame(parent) {
  QJsonObject shownDescriptions = QJsonDocument::fromJson(QString::fromStdString(params.get("ShownToggleDescriptions")).toUtf8()).object();
  QString className = this->metaObject()->className();

  if (!shownDescriptions.value(className).toBool(false)) {
    forceOpenDescriptions = true;
    shownDescriptions.insert(className, true);
    params.put("ShownToggleDescriptions", QJsonDocument(shownDescriptions).toJson(QJsonDocument::Compact).toStdString());
  }

  mainLayout = new QStackedLayout(this);

  QWidget *koipilotWidget = new QWidget(this);
  QVBoxLayout *koipilotLayout = new QVBoxLayout(koipilotWidget);
  koipilotLayout->setContentsMargins(50, 25, 50, 25);
  koipilotWidget->setLayout(koipilotLayout);

  koipilotPanel = new ScrollView(koipilotWidget, this);
  mainLayout->addWidget(koipilotPanel);
  koipilotPanel->setWidget(koipilotWidget);

  KoiPilotListWidget *list = new KoiPilotListWidget(this);
  koipilotLayout->addWidget(list);

  std::vector<QString> togglePresets{tr("Minimal"), tr("Standard"), tr("Advanced"), tr("Developer")};
  togglePreset = new KoiPilotButtonsControl(tr("Tuning Level"),
                                             tr("Choose your tuning level. Lower levels keep it simple; higher levels unlock more toggles for finer control.\n\n"
                                                "Minimal - Ideal for those who prefer simplicity or ease of use\n"
                                                "Standard - Recommended for most users for a balanced experience\n"
                                                "Advanced - Fine-tuning for experienced users\n"
                                                "Developer - Highly customizable settings for seasoned enthusiasts"),
                                              "../../koipilot/assets/toggle_icons/icon_tuning.png", togglePresets, true);
  QObject::connect(togglePreset, &KoiPilotButtonsControl::buttonClicked, [this](int id) {
    tuningLevel = id;

    params.putInt("TuningLevel", tuningLevel);

    updateVariables();

    if (id == 3) {
      ConfirmationDialog::alert(tr("WARNING: These settings are risky and can drastically change how openpilot drives. Only change if you fully understand what they do!"), this);
    }
  });
  togglePreset->setCheckedButton(params.getInt("TuningLevel"));
  if (forceOpenDescriptions) {
    togglePreset->showDescription();
  }
  list->addItem(togglePreset, true);

  createPanelButtons(list);

  QObject::connect(parent, &SettingsWindow::closePanel, this, &KoiPilotSettingsWindow::closePanel);
  QObject::connect(parent, &SettingsWindow::closeSubPanel, this, &KoiPilotSettingsWindow::closeSubPanel);
  QObject::connect(parent, &SettingsWindow::closeSubSubPanel, this, &KoiPilotSettingsWindow::closeSubSubPanel);
  QObject::connect(parent, &SettingsWindow::closeSubSubSubPanel, this, &KoiPilotSettingsWindow::closeSubSubSubPanel);
  QObject::connect(parent, &SettingsWindow::updateMetric, this, &KoiPilotSettingsWindow::updateMetric);
  QObject::connect(parent, &SettingsWindow::updateTuningLevel, this, &KoiPilotSettingsWindow::updateTuningLevel);
  QObject::connect(uiState(), &UIState::offroadTransition, this, &KoiPilotSettingsWindow::updateVariables);
  QObject::connect(uiState(), &UIState::uiUpdate, this, &KoiPilotSettingsWindow::updateState);

  koipilotToggleLevels = QJsonDocument::fromJson(params_memory.get("KoiPilotTuningLevels", true).c_str()).object();
  tuningLevel = params.getInt("TuningLevel");

  closeSubPanel();
  updateMetric(params.getBool("IsMetric"), true);
  updateVariables();
}

void KoiPilotSettingsWindow::updateTuningLevel() {
  tuningLevel = params.getInt("TuningLevel");
  togglePreset->setCheckedButton(params.getInt("TuningLevel"));

  updateVariables();
}

void KoiPilotSettingsWindow::showEvent(QShowEvent *event) {
  updateTuningLevel();

  static bool alertShown = false;

  if (forceOpenDescriptions) {
    togglePreset->showDescription();

    drivingPanelButtons->showDescription();
    navigationPanelButtons->showDescription();
    soundPanelButtons->showDescription();
    systemPanelButtons->showDescription();
    themePanelButtons->showDescription();
    vehiclePanelButtons->showDescription();

    if (!alertShown) {
      ConfirmationDialog::alert(tr("All toggle descriptions are currently expanded. You can tap a toggle's name to open or close its description at any time!"), this);
      alertShown = true;
    }
  }
}

void KoiPilotSettingsWindow::hideEvent(QHideEvent *event) {
  closePanel();
}

void KoiPilotSettingsWindow::closePanel() {
  if (forceOpenDescriptions) {
    togglePreset->showDescription();

    drivingPanelButtons->showDescription();
    navigationPanelButtons->showDescription();
    soundPanelButtons->showDescription();
    systemPanelButtons->showDescription();
    themePanelButtons->showDescription();
    vehiclePanelButtons->showDescription();
  }

  mainLayout->setCurrentWidget(koipilotPanel);

  panelOpen = false;

  updateKoiPilotToggles();
}

void KoiPilotSettingsWindow::updateState() {
  KoiPilotUIState &fs = *koipilotUIState();
  KoiPilotUIScene &koipilot_scene = fs.koipilot_scene;

  koipilot_scene.koipilot_panel_active = panelOpen && keepScreenOn;
}

void KoiPilotSettingsWindow::updateVariables() {
  KoiPilotUIState &fs = *koipilotUIState();
  QJsonObject &koipilot_toggles = fs.koipilot_toggles;

  std::string carParams = params.get("CarParamsPersistent");
  if (!carParams.empty()) {
    AlignedBuffer aligned_buf;
    capnp::FlatArrayMessageReader cmsg(aligned_buf.align(carParams.data(), carParams.size()));
    cereal::CarParams::Reader CP = cmsg.getRoot<cereal::CarParams>();
    cereal::CarParams::SafetyModel safetyModel = CP.getSafetyConfigs()[0].getSafetyModel();

    std::string carFingerprint = CP.getCarFingerprint();
    carMake = CP.getCarName();

    friction = CP.getLateralTuning().getTorque().getFriction();
    hasBSM = CP.getEnableBsm();
    hasDashSpeedLimits = carMake == "ford" || carMake == "hyundai" || carMake == "toyota";
    hasExperimentalOpenpilotLongitudinal = CP.getExperimentalLongitudinalAvailable();
    hasNNFFLog = nnffLogFileExists(QString::fromStdString(carFingerprint));
    hasOpenpilotLongitudinal = hasLongitudinalControl(CP);
    hasPCMCruise = CP.getPcmCruise();
    hasPedal = CP.getEnableGasInterceptor();
    hasRadar = !CP.getRadarUnavailable();
    hasSDSU = koipilot_toggles.value("has_sdsu").toBool();
    hasSNG = CP.getAutoResumeSng();
    hasZSS = koipilot_toggles.value("has_zss").toBool();
    isAngleCar = CP.getSteerControlType() == cereal::CarParams::SteerControlType::ANGLE;
    isBolt = carFingerprint == "CHEVROLET_BOLT_CC" || carFingerprint == "CHEVROLET_BOLT_EUV";
    isGM = carMake == "gm";
    isHKG = carMake == "hyundai";
    isHKGCanFd = isHKG && safetyModel == cereal::CarParams::SafetyModel::HYUNDAI_CANFD;
    isHonda = carMake == "honda";
    isHondaNidec = isHonda && safetyModel == cereal::CarParams::SafetyModel::HONDA_NIDEC;
    isSubaru = carMake == "subaru";
    isTorqueCar = CP.getLateralTuning().which() == cereal::CarParams::LateralTuning::TORQUE;
    isToyota = carMake == "toyota";
    isTSK = CP.getSecOcRequired();
    isVolt = carFingerprint == "CHEVROLET_VOLT";
    latAccelFactor = CP.getLateralTuning().getTorque().getLatAccelFactor();
    longitudinalActuatorDelay = CP.getLongitudinalActuatorDelay();
    startAccel = CP.getStartAccel();
    steerActuatorDelay = CP.getSteerActuatorDelay();
    steerKp = 1.0;
    steerRatio = CP.getSteerRatio();
    stopAccel = CP.getStopAccel();
    stoppingDecelRate = CP.getStoppingDecelRate();
    vEgoStarting = CP.getVEgoStarting();
    vEgoStopping = CP.getVEgoStopping();

    float currentDelayStock = params.getFloat("SteerDelayStock");
    float currentFrictionStock = params.getFloat("SteerFrictionStock");
    float currentKPStock = params.getFloat("SteerKPStock");
    float currentLatAccelStock = params.getFloat("SteerLatAccelStock");
    float currentLongDelayStock = params.getFloat("LongitudinalActuatorDelayStock");
    float currentStartAccelStock = params.getFloat("StartAccelStock");
    float currentSteerRatioStock = params.getFloat("SteerRatioStock");
    float currentStopAccelStock = params.getFloat("StopAccelStock");
    float currentStoppingDecelRateStock = params.getFloat("StoppingDecelRateStock");
    float currentVEgoStartingStock = params.getFloat("VEgoStartingStock");
    float currentVEgoStoppingStock = params.getFloat("VEgoStoppingStock");

    if (currentDelayStock != steerActuatorDelay && steerActuatorDelay != 0) {
      if (params.getFloat("SteerDelay") == currentDelayStock || currentDelayStock == 0) {
        params.putFloat("SteerDelay", steerActuatorDelay);
      }
      params.putFloat("SteerDelayStock", steerActuatorDelay);
    }

    if (currentFrictionStock != friction && friction != 0) {
      if (params.getFloat("SteerFriction") == currentFrictionStock || currentFrictionStock == 0) {
        params.putFloat("SteerFriction", friction);
      }
      params.putFloat("SteerFrictionStock", friction);
    }

    if (currentKPStock != steerKp && steerKp != 0) {
      if (params.getFloat("SteerKP") == currentKPStock || currentKPStock == 0) {
        params.putFloat("SteerKP", steerKp);
      }
      params.putFloat("SteerKPStock", steerKp);
    }

    if (currentLatAccelStock != latAccelFactor && latAccelFactor != 0) {
      if (params.getFloat("SteerLatAccel") == currentLatAccelStock || currentLatAccelStock == 0) {
        params.putFloat("SteerLatAccel", latAccelFactor);
      }
      params.putFloat("SteerLatAccelStock", latAccelFactor);
    }

    if (currentLongDelayStock != longitudinalActuatorDelay && longitudinalActuatorDelay != 0) {
      if (params.getFloat("LongitudinalActuatorDelay") == currentLongDelayStock || currentLongDelayStock == 0) {
        params.putFloat("LongitudinalActuatorDelay", longitudinalActuatorDelay);
      }
      params.putFloat("LongitudinalActuatorDelayStock", longitudinalActuatorDelay);
    }

    if (currentStartAccelStock != startAccel && startAccel != 0) {
      if (params.getFloat("StartAccel") == currentStartAccelStock || currentStartAccelStock == 0) {
        params.putFloat("StartAccel", startAccel);
      }
      params.putFloat("StartAccelStock", startAccel);
    }

    if (currentSteerRatioStock != steerRatio && steerRatio != 0) {
      if (params.getFloat("SteerRatio") == currentSteerRatioStock || currentSteerRatioStock == 0) {
        params.putFloat("SteerRatio", steerRatio);
      }
      params.putFloat("SteerRatioStock", steerRatio);
    }

    if (currentStopAccelStock != stopAccel && stopAccel != 0) {
      if (params.getFloat("StopAccel") == currentStopAccelStock || currentStopAccelStock == 0) {
        params.putFloat("StopAccel", stopAccel);
      }
      params.putFloat("StopAccelStock", stopAccel);
    }

    if (currentStoppingDecelRateStock != stoppingDecelRate && stoppingDecelRate != 0) {
      if (params.getFloat("StoppingDecelRate") == currentStoppingDecelRateStock || currentStoppingDecelRateStock == 0) {
        params.putFloat("StoppingDecelRate", stoppingDecelRate);
      }
      params.putFloat("StoppingDecelRateStock", stoppingDecelRate);
    }

    if (currentVEgoStartingStock != vEgoStarting && vEgoStarting != 0) {
      if (params.getFloat("VEgoStarting") == currentVEgoStartingStock || currentVEgoStartingStock == 0) {
        params.putFloat("VEgoStarting", vEgoStarting);
      }
      params.putFloat("VEgoStartingStock", vEgoStarting);
    }

    if (currentVEgoStoppingStock != vEgoStopping && vEgoStopping != 0) {
      if (params.getFloat("VEgoStopping") == currentVEgoStoppingStock || currentVEgoStoppingStock == 0) {
        params.putFloat("VEgoStopping", vEgoStopping);
      }
      params.putFloat("VEgoStoppingStock", vEgoStopping);
    }
  }

  std::string koipilotCarParams = params.get("KoiPilotCarParamsPersistent");
  if (!koipilotCarParams.empty()) {
    AlignedBuffer aligned_buf;
    capnp::FlatArrayMessageReader fpcmsg(aligned_buf.align(koipilotCarParams.data(), koipilotCarParams.size()));
    cereal::KoiPilotCarParams::Reader FPCP = fpcmsg.getRoot<cereal::KoiPilotCarParams>();

    canUsePedal = FPCP.getCanUsePedal();
    canUseSDSU = FPCP.getCanUseSDSU();
    openpilotLongitudinalControlDisabled = FPCP.getOpenpilotLongitudinalControlDisabled();
  }

  std::string liveTorqueParameters = params.get("LiveTorqueParameters");
  if (!liveTorqueParameters.empty()) {
    AlignedBuffer aligned_buf;
    capnp::FlatArrayMessageReader reader(aligned_buf.align(liveTorqueParameters.data(), liveTorqueParameters.size()));
    cereal::Event::Reader event = reader.getRoot<cereal::Event>();
    cereal::LiveTorqueParametersData::Reader LTP = event.getLiveTorqueParameters();

    hasAutoTune = LTP.getUseParams();
  }

  drivingPanelButtons->setVisibleButton(0, tuningLevel >= koipilotToggleLevels.value("Model").toDouble());
  drivingPanelButtons->setVisibleButton(1, hasOpenpilotLongitudinal);

  systemPanelButtons->setVisibleButton(1, tuningLevel >= koipilotToggleLevels.value("DeviceManagement").toDouble() || tuningLevel >= koipilotToggleLevels.value("ScreenManagement").toDouble());

  vehiclePanelButtons->setVisibleButton(1, tuningLevel >= koipilotToggleLevels.value("WheelControls").toDouble());

  update();
}
