#pragma once

#include <set>

#include "koipilot/ui/qt/offroad/koipilot_settings.h"

class KoiPilotModelPanel : public KoiPilotListWidget {
  Q_OBJECT

public:
  explicit KoiPilotModelPanel(KoiPilotSettingsWindow *parent);

signals:
  void openSubPanel();

protected:
  void showEvent(QShowEvent *event) override;

private:
  void updateModelLabels(KoiPilotListWidget *labelsList);
  void updateState(const UIState &s, const KoiPilotUIState &fs);
  void updateToggles();

  bool allModelsDownloaded;
  bool allModelsDownloading;
  bool cancellingDownload;
  bool finalizingDownload;
  bool forceOpenDescriptions;
  bool modelDownloading;
  bool noModelsDownloaded;
  bool started;

  std::map<QString, AbstractControl*> toggles;

  ButtonControl *selectModelButton;

  KoiPilotButtonsControl *deleteModelButton;
  KoiPilotButtonsControl *downloadModelButton;

  KoiPilotSettingsWindow *parent;

  Params params;
  Params params_cache{"/cache/params"};
  Params params_default{"/dev/shm/params_default"};
  Params params_memory{"/dev/shm/params"};

  QDir modelDir{"/data/models/"};

  QMap<QString, QString> modelFileToNameMap;
  QMap<QString, QString> modelFileToNameMapProcessed;

  QString currentModel;

  QStringList availableModelNames;
};
