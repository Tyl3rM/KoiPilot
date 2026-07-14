#pragma once

#include "koipilot/ui/qt/offroad/koipilot_settings.h"

class KoiPilotDevicePanel : public KoiPilotListWidget {
  Q_OBJECT

public:
  explicit KoiPilotDevicePanel(KoiPilotSettingsWindow *parent);

signals:
  void openSubPanel();

protected:
  void showEvent(QShowEvent *event) override;

private:
  void updateState(const UIState &s);
  void updateToggles();

  bool forceOpenDescriptions;
  bool started;

  std::map<QString, AbstractControl*> toggles;

  QSet<QString> deviceManagementKeys = {"DeviceShutdown", "KoiPilotTelemetry", "HigherBitrate", "IncreaseThermalLimits", "LowVoltageShutdown", "NoLogging", "NoUploads", "UseKonikServer"};
  QSet<QString> screenKeys = {"ScreenBrightness", "ScreenBrightnessOnroad", "ScreenRecorder", "ScreenTimeout", "ScreenTimeoutOnroad", "StandbyMode"};

  QSet<QString> parentKeys;

  KoiPilotSettingsWindow *parent;

  QJsonObject koipilotToggleLevels;

  Params params;
};
