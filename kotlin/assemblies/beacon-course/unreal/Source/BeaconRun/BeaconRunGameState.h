#pragma once

#include "BeaconCourseLayout.h"
#include "GameFramework/GameStateBase.h"
#include "BeaconRunGameState.generated.h"

class AStaticMeshActor;
class UStaticMesh;
class USoundBase;

USTRUCT()
struct FBeaconRunProgress
{
    GENERATED_BODY()

    UPROPERTY()
    int32 CompletedBeacons = 0;

    UPROPERTY()
    bool bFinished = false;

    UPROPERTY()
    double StartedAt = 0.0;

    UPROPERTY()
    double FinishedAt = 0.0;
};

UCLASS()
class ABeaconRunGameState : public AGameStateBase
{
    GENERATED_BODY()

public:
    ABeaconRunGameState();
    void BeginPlay() override;
    void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
    void PublishProgress(int32 CompletedBeacons, bool bFinished, double StartedAt, double FinishedAt);

    int32 CompletedBeacons() const { return Progress.CompletedBeacons; }
    bool IsExitUnlocked() const { return CompletedBeacons() == BeaconCourseLayout::BeaconCount; }
    bool IsFinished() const { return Progress.bFinished; }
    double ElapsedSeconds() const;

private:
    UFUNCTION()
    void OnRep_Progress(const FBeaconRunProgress& Previous);

    AStaticMeshActor* AddShape(UStaticMesh* Mesh, FVector Location, FVector Scale, bool bCollides);
    void UpdateCoursePresentation();

    UPROPERTY(ReplicatedUsing=OnRep_Progress)
    FBeaconRunProgress Progress;

    UPROPERTY()
    TObjectPtr<UStaticMesh> CubeMesh;

    UPROPERTY()
    TObjectPtr<UStaticMesh> SphereMesh;

    UPROPERTY()
    TObjectPtr<USoundBase> BeaconChime;

    UPROPERTY()
    TObjectPtr<AStaticMeshActor> ExitGate;

    UPROPERTY()
    TArray<TObjectPtr<AStaticMeshActor>> BeaconMeshes;
};
