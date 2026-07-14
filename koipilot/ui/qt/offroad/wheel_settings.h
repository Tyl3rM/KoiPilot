#pragma once

#include <set>

#include "koipilot/ui/qt/offroad/koipilot_settings.h"

class KoiPilotWheelPanel : public KoiPilotListWidget {
  Q_OBJECT

public:
  explicit KoiPilotWheelPanel(KoiPilotSettingsWindow *parent);

protected:
  void showEvent(QShowEvent *event) override;

private:
  void updateToggles();

  bool forceOpenDescriptions;

  std::map<QString, AbstractControl*> toggles;

  KoiPilotSettingsWindow *parent;

  Params params;

  QJsonObject koipilotToggleLevels;
};
