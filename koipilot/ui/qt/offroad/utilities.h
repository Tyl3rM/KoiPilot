#pragma once

#include "koipilot/ui/qt/offroad/koipilot_settings.h"

class KoiPilotUtilitiesPanel : public KoiPilotListWidget {
  Q_OBJECT

public:
  explicit KoiPilotUtilitiesPanel(KoiPilotSettingsWindow *parent);

private:
  KoiPilotSettingsWindow *parent;

  Params params;
  Params params_memory{"/dev/shm/params"};
};
