#include "BeaconRunGameState.h"

#include "Components/DirectionalLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/DirectionalLight.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/World.h"
#include "Kismet/GameplayStatics.h"
#include "Net/UnrealNetwork.h"
#include "Sound/SoundBase.h"
#include "UObject/ConstructorHelpers.h"

using namespace BeaconCourseLayout;

ABeaconRunGameState::ABeaconRunGameState()
{
    static ConstructorHelpers::FObjectFinder<UStaticMesh> Cube(TEXT("/Engine/BasicShapes/Cube.Cube"));
    static ConstructorHelpers::FObjectFinder<UStaticMesh> Sphere(TEXT("/Engine/BasicShapes/Sphere.Sphere"));
    CubeMesh = Cube.Object;
    SphereMesh = Sphere.Object;
}

void ABeaconRunGameState::BeginPlay()
{
    Super::BeginPlay();

    UStaticMesh* BeaconMesh = LoadObject<UStaticMesh>(
        nullptr, TEXT("/Game/Props/asset/StaticMeshes/Beacon.Beacon"));
    if (GetNetMode() != NM_DedicatedServer)
    {
        BeaconChime = LoadObject<USoundBase>(nullptr, TEXT("/Game/Audio/BeaconChime.BeaconChime"));
        if (auto* Sun = GetWorld()->SpawnActor<ADirectionalLight>(FVector::ZeroVector, FRotator(-46, -26, 0)))
        {
            auto* Light = CastChecked<UDirectionalLightComponent>(Sun->GetLightComponent());
            Light->SetMobility(EComponentMobility::Movable);
            Light->SetIntensity(5.0f);
        }
    }

    // Each world constructs the same fixed course. Only progress crosses the network.
    AddShape(CubeMesh, FVector(850, 0, -15), FVector(20.0, 10.0, 0.3), true);
    for (const FVector& Point : Checkpoints)
    {
        BeaconMeshes.Add(AddShape(BeaconMesh ? BeaconMesh : SphereMesh.Get(), Point, FVector(0.75), false));
        AddShape(CubeMesh, FVector(Point.X, Point.Y, 14), FVector(1.05, 1.05, 0.28), true);
    }
    AddShape(CubeMesh, Finish + FVector(0, -160, 0), FVector(0.4, 0.4, 2.2), true);
    AddShape(CubeMesh, Finish + FVector(0, 160, 0), FVector(0.4, 0.4, 2.2), true);
    AddShape(CubeMesh, Finish + FVector(0, 0, 106), FVector(0.4, 3.6, 0.25), true);
    ExitGate = AddShape(CubeMesh, Finish, FVector(0.24, 2.8, 2.0), true);
    UpdateCoursePresentation();
}

void ABeaconRunGameState::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(ABeaconRunGameState, Progress);
}

void ABeaconRunGameState::PublishProgress(int32 Count, bool bFinished, double StartedAt, double FinishedAt)
{
    check(HasAuthority());
    const FBeaconRunProgress Previous = Progress;
    Progress.CompletedBeacons = Count;
    Progress.bFinished = bFinished;
    Progress.StartedAt = StartedAt;
    Progress.FinishedAt = FinishedAt;
    OnRep_Progress(Previous);
    ForceNetUpdate();
}

double ABeaconRunGameState::ElapsedSeconds() const
{
    const double End = Progress.bFinished ? Progress.FinishedAt : GetServerWorldTimeSeconds();
    return FMath::Max(0.0, End - Progress.StartedAt);
}

void ABeaconRunGameState::OnRep_Progress(const FBeaconRunProgress& Previous)
{
    UpdateCoursePresentation();
    if (BeaconChime && IsActorInitialized() && Previous.StartedAt == Progress.StartedAt &&
        Previous.CompletedBeacons < Progress.CompletedBeacons)
    {
        UGameplayStatics::PlaySoundAtLocation(this, BeaconChime, Checkpoints[Progress.CompletedBeacons - 1]);
    }
}

void ABeaconRunGameState::UpdateCoursePresentation()
{
    for (int32 Index = 0; Index < BeaconMeshes.Num(); ++Index)
    {
        if (AStaticMeshActor* Beacon = BeaconMeshes[Index])
        {
            Beacon->SetActorHiddenInGame(Index < CompletedBeacons());
        }
    }
    if (ExitGate)
    {
        ExitGate->SetActorHiddenInGame(IsExitUnlocked());
        ExitGate->SetActorEnableCollision(!IsExitUnlocked());
    }
}

AStaticMeshActor* ABeaconRunGameState::AddShape(UStaticMesh* Mesh, FVector Location, FVector Scale, bool bCollides)
{
    FActorSpawnParameters Spawn;
    Spawn.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    Spawn.CustomPreSpawnInitialization = [Mesh, bCollides](AActor* Actor)
    {
        auto* Component = CastChecked<AStaticMeshActor>(Actor)->GetStaticMeshComponent();
        Component->SetStaticMesh(Mesh);
        Component->SetCollisionProfileName(bCollides ? TEXT("BlockAll") : TEXT("NoCollision"));
    };
    return GetWorld()->SpawnActor<AStaticMeshActor>(AStaticMeshActor::StaticClass(),
        FTransform(FRotator::ZeroRotator, Location, Scale), Spawn);
}
