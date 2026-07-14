#pragma once

#include "koipilot/ui/qt/offroad/koipilot_settings.h"

class KoiPilotLateralPanel : public KoiPilotListWidget {
  Q_OBJECT

public:
  explicit KoiPilotLateralPanel(KoiPilotSettingsWindow *parent);

signals:
  void openSubPanel();

protected:
  void showEvent(QShowEvent *event) override;

private:
  void updateMetric(bool metric, bool bootRun);
  void updateState(const UIState &s);
  void updateToggles();

  bool forceOpenDescriptions;
  bool started;

  std::map<QString, AbstractControl*> toggles;

  QSet<QString> advancedLateralTuneKeys = {"ForceAutoTune", "ForceAutoTuneOff", "ForceTorqueController", "SteerDelay", "SteerFriction", "SteerLatAccel", "SteerKP", "SteerRatio"};
  QSet<QString> aolKeys = {"AlwaysOnLateralLKAS", "AlwaysOnLateralMain", "PauseAOLOnBrake"};
  QSet<QString> laneChangeKeys = {"LaneChangeTime", "LaneDetectionWidth", "MinimumLaneChangeSpeed", "NudgelessLaneChange", "OneLaneChange"};
  QSet<QString> lateralTuneKeys = {"NNFF", "NNFFLite", "TurnDesires"};
  QSet<QString> qolKeys = {"PauseLateralSpeed"};

  QSet<QString> parentKeys;

  KoiPilotParamValueButtonControl *steerDelayToggle;
  KoiPilotParamValueButtonControl *steerFrictionToggle;
  KoiPilotParamValueButtonControl *steerLatAccelToggle;
  KoiPilotParamValueButtonControl *steerKPToggle;
  KoiPilotParamValueButtonControl *steerRatioToggle;

  KoiPilotSettingsWindow *parent;

  QJsonObject koipilotToggleLevels;

  Params params;
};
