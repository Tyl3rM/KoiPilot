#pragma once

#include "koipilot/ui/qt/offroad/koipilot_settings.h"

class KoiPilotThemesPanel : public KoiPilotListWidget {
  Q_OBJECT

public:
  explicit KoiPilotThemesPanel(KoiPilotSettingsWindow *parent);

protected:
  void showEvent(QShowEvent *event) override;

signals:
  void openSubPanel();

private:
  void updateState(const UIState &s, const KoiPilotUIState &fs);
  void updateToggles();

  bool cancellingDownload;
  bool colorDownloading;
  bool colorsDownloaded;
  bool distanceIconDownloading;
  bool distanceIconsDownloaded;
  bool finalizingDownload;
  bool forceOpenDescriptions;
  bool iconDownloading;
  bool iconsDownloaded;
  bool randomThemes;
  bool signalDownloading;
  bool signalsDownloaded;
  bool soundDownloading;
  bool soundsDownloaded;
  bool themeDownloading;
  bool wheelDownloading;
  bool wheelsDownloaded;

  std::map<QString, AbstractControl*> toggles;

  QSet<QString> customThemeKeys = {"CustomColors", "CustomDistanceIcons", "CustomIcons", "CustomSignals", "CustomSounds", "DownloadStatusLabel", "WheelIcon"};

  QSet<QString> parentKeys;

  KoiPilotButtonsControl *manageCustomColorsButton;
  KoiPilotButtonsControl *manageCustomIconsButton;
  KoiPilotButtonsControl *manageCustomSignalsButton;
  KoiPilotButtonsControl *manageCustomSoundsButton;
  KoiPilotButtonsControl *manageDistanceIconsButton;
  KoiPilotButtonsControl *manageWheelIconsButton;

  KoiPilotSettingsWindow *parent;

  LabelControl *downloadStatusLabel;

  QDir themePacksDirectory{"/data/themes/theme_packs/"};
  QDir wheelsDirectory{"/data/themes/steering_wheels/"};

  QJsonObject koipilotToggleLevels;

  QString colorSchemeToDownload;
  QString distanceIconPackToDownload;
  QString iconPackToDownload;
  QString signalAnimationToDownload;
  QString soundPackToDownload;
  QString wheelToDownload;

  Params params;
  Params params_memory{"/dev/shm/params"};
};
