#pragma once

#include "koipilot/ui/qt/offroad/koipilot_settings.h"

class KoiPilotSoundsPanel : public KoiPilotListWidget {
  Q_OBJECT

public:
  explicit KoiPilotSoundsPanel(KoiPilotSettingsWindow *parent);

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

  QSet<QString> alertVolumeControlKeys {"DisengageVolume", "EngageVolume", "PromptDistractedVolume", "PromptVolume", "RefuseVolume", "WarningImmediateVolume", "WarningSoftVolume"};
  QSet<QString> customAlertsKeys {"GoatScream", "GreenLightAlert", "LeadDepartingAlert", "LoudBlindspotAlert", "SpeedLimitChangedAlert"};

  QSet<QString> parentKeys;

  KoiPilotSettingsWindow *parent;

  QJsonObject koipilotToggleLevels;

  Params params;
  Params params_memory{"/dev/shm/params"};
};
