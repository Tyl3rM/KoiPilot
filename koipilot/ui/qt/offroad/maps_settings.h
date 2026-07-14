#pragma once

#include "koipilot/ui/qt/offroad/koipilot_settings.h"
#include "koipilot/ui/qt/widgets/navigation_functions.h"

class KoiPilotMapsPanel : public KoiPilotListWidget {
  Q_OBJECT

public:
  explicit KoiPilotMapsPanel(KoiPilotSettingsWindow *parent);

signals:
  void openSubPanel();

protected:
  void showEvent(QShowEvent *event) override;

private:
  void cancelDownload();
  void startDownload();
  void updateDownloadLabels(std::string &osmDownloadProgress);
  void updateState(const UIState &s, const KoiPilotUIState &fs);

  bool cancellingDownload;
  bool forceOpenDescriptions;
  bool hasMapsSelected;

  ButtonControl *downloadMapsButton;
  ButtonControl *removeMapsButton;
  ButtonControl *resetMapdButton;

  ButtonParamControl *preferredSchedule;

  KoiPilotButtonsControl *selectMaps;

  KoiPilotSettingsWindow *parent;

  LabelControl *downloadETA;
  LabelControl *downloadStatus;
  LabelControl *downloadTimeElapsed;
  LabelControl *lastMapsDownload;
  LabelControl *mapsSize;

  Params params;
  Params params_memory{"/dev/shm/params"};

  QDateTime startTime;

  QDir mapsFolderPath{"/data/media/0/osm/offline"};

  QElapsedTimer elapsedTime;
};
