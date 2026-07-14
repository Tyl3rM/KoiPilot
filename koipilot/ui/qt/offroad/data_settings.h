#pragma once

#include "koipilot/ui/qt/offroad/koipilot_settings.h"

class KoiPilotDataPanel : public KoiPilotListWidget {
  Q_OBJECT

public:
  explicit KoiPilotDataPanel(KoiPilotSettingsWindow *parent);

signals:
  void openSubPanel();

private:
  void updateStatsLabels(KoiPilotListWidget *labelsList);

  bool isMetric;

  KoiPilotSettingsWindow *parent;

  Params params;
  Params params_cache{"/cache/params"};
};
