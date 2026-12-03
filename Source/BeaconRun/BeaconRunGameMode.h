#pragma once

#include "BeaconCourse.h"
#include "GameFramework/GameModeBase.h"
#include "BeaconRunGameMode.generated.h"

class AStaticMeshActor;
class UStaticMesh;
class USoundBase;

UCLASS()
class ABeaconRunGameMode : public AGameModeBase
{
    GENERATED_BODY()

public:
    ABeaconRunGameMode();

    void StartPlay() override;
    void RestartPlayer(AController* Player) override;
    void Tick(float DeltaSeconds) override;
    void ResetCourse(APawn* Pawn);

    int32 CompletedBeacons() const { return Course.Completed(); }
    int32 BeaconCount() const { return Checkpoints.Num(); }
    bool IsExitUnlocked() const { return Course.IsExitUnlocked(); }
    bool IsFinished() const { return Course.IsFinished(); }
    double ElapsedSeconds() const;

private:
    void UpdateCoursePresentation();
    void LoadCourse();
    void SaveCourse() const;
    FVector ResumePosition() const;
    AStaticMeshActor* AddShape(UStaticMesh* Mesh, FVector Location, FVector Scale, bool bCollides);

    UPROPERTY()
    TObjectPtr<UStaticMesh> CubeMesh;

    UPROPERTY()
    TObjectPtr<UStaticMesh> SphereMesh;

    UPROPERTY()
    TArray<TObjectPtr<AStaticMeshActor>> BeaconMeshes;

    UPROPERTY()
    TObjectPtr<USoundBase> BeaconChime;

    UPROPERTY()
    TObjectPtr<AStaticMeshActor> ExitGate;

    TArray<FVector> Checkpoints;
    FVector Finish = FVector(1700, 0, 110);
    FBeaconCourse Course{3};
    double StartedAt = 0.0;
    double FinishedAt = 0.0;
};
