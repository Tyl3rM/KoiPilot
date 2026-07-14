#pragma once

#include "koipilot/ui/qt/offroad/koipilot_settings.h"

class KoiPilotNavigationPanel : public KoiPilotListWidget {
  Q_OBJECT

public:
  explicit KoiPilotNavigationPanel(KoiPilotSettingsWindow *parent);

signals:
  void closeSubPanel();
  void openSubPanel();

protected:
  void hideEvent(QHideEvent *event);
  void showEvent(QShowEvent *event) override;

private:
  void createKeyControl(ButtonControl *&control, const QString &label, const std::string &paramKey, const QString &prefix, const int &minLength, KoiPilotListWidget *list);
  void mousePressEvent(QMouseEvent *event);
  void updateButtons();
  void updateState(const UIState &s, const KoiPilotUIState &fs);
  void updateStep();

  bool forceOpenDescriptions;
  bool mapboxPublicKeySet;
  bool mapboxSecretKeySet;
  bool setupCompleted;

  ButtonControl *amapKeyControl1;
  ButtonControl *amapKeyControl2;
  KoiPilotButtonsControl *publicMapboxKeyControl;
  KoiPilotButtonsControl *secretMapboxKeyControl;
  ButtonControl *setupButton;

  KoiPilotButtonControl *updateSpeedLimitsToggle;

  KoiPilotButtonsControl *searchInput;

  KoiPilotSettingsWindow *parent;

  LabelControl *ipLabel;

  Params params;
  Params params_cache{"/cache/params"};
  Params params_memory{"/dev/shm/params"};

  QLabel *imageLabel;

  QNetworkAccessManager *networkManager;

  QStackedLayout *primelessLayout;
};
