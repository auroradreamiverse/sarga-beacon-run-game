#pragma once

#include "BeaconCourse.h"
#include "BeaconCourseLayout.h"
#include "GameFramework/GameModeBase.h"
#include "BeaconRunGameMode.generated.h"

UCLASS()
class BEACONRUN_API ABeaconRunGameMode : public AGameModeBase
{
    GENERATED_BODY()

public:
    ABeaconRunGameMode();

    void StartPlay() override;
    void RestartPlayer(AController* Player) override;
    void Tick(float DeltaSeconds) override;
    void ResetCourse(APawn* Pawn);

    int32 CompletedBeacons() const { return Course.Completed(); }
    int32 BeaconCount() const { return BeaconCourseLayout::BeaconCount; }
    bool IsExitUnlocked() const { return Course.IsExitUnlocked(); }
    bool IsFinished() const { return Course.IsFinished(); }
    double ElapsedSeconds() const;

private:
    void PublishProgress() const;
    void LoadCourse();
    void SaveCourse() const;
    FVector ResumePosition() const;

    FBeaconCourse Course{BeaconCourseLayout::BeaconCount};
    double StartedAt = 0.0;
    double FinishedAt = 0.0;
};
