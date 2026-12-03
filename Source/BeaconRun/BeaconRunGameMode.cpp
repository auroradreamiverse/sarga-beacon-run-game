#include "BeaconRunGameMode.h"

#include "BeaconRunHud.h"
#include "BeaconRunPawn.h"
#include "BeaconRunSave.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/DirectionalLight.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Sound/SoundBase.h"
#include "UObject/ConstructorHelpers.h"

namespace
{
const FVector StartPosition(0, 0, 116);
constexpr TCHAR SaveSlot[] = TEXT("BeaconRunCourse");
constexpr double VisitRadius = 160.0;
}

ABeaconRunGameMode::ABeaconRunGameMode()
{
    DefaultPawnClass = ABeaconRunPawn::StaticClass();
    HUDClass = ABeaconRunHud::StaticClass();
    PrimaryActorTick.bCanEverTick = true;

    static ConstructorHelpers::FObjectFinder<UStaticMesh> Cube(TEXT("/Engine/BasicShapes/Cube.Cube"));
    static ConstructorHelpers::FObjectFinder<UStaticMesh> Sphere(TEXT("/Engine/BasicShapes/Sphere.Sphere"));
    CubeMesh = Cube.Object;
    SphereMesh = Sphere.Object;
    Checkpoints = {FVector(400, 0, 108), FVector(830, 230, 108), FVector(1250, -180, 108)};
}

void ABeaconRunGameMode::StartPlay()
{
    Super::StartPlay();

    UStaticMesh* BeaconMesh = LoadObject<UStaticMesh>(
        nullptr, TEXT("/Game/Props/candidate/StaticMeshes/Beacon.Beacon"));
    BeaconChime = LoadObject<USoundBase>(nullptr, TEXT("/Game/Audio/BeaconChime.BeaconChime"));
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

    if (auto* Sun = GetWorld()->SpawnActor<ADirectionalLight>(FVector::ZeroVector, FRotator(-46, -26, 0)))
    {
        CastChecked<UDirectionalLightComponent>(Sun->GetLightComponent())->SetIntensity(5.0f);
    }
    StartedAt = GetWorld()->GetTimeSeconds();
    LoadCourse();
    UpdateCoursePresentation();
    if (Course.Completed() > 0)
    {
        if (auto* Pawn = UGameplayStatics::GetPlayerPawn(this, 0))
        {
            Pawn->SetActorLocation(ResumePosition(), false, nullptr, ETeleportType::TeleportPhysics);
        }
    }
}

void ABeaconRunGameMode::RestartPlayer(AController* Player)
{
    RestartPlayerAtTransform(Player, FTransform(ResumePosition()));
}

void ABeaconRunGameMode::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    const auto* Player = GetWorld()->GetFirstPlayerController();
    const APawn* Pawn = Player ? Player->GetPawn() : nullptr;
    if (!Pawn || Course.IsFinished())
    {
        return;
    }

    const int32 Next = Course.Completed();
    const FVector Position = Pawn->GetActorLocation();
    if (Checkpoints.IsValidIndex(Next) && FVector::DistSquared(Position, Checkpoints[Next]) <= FMath::Square(VisitRadius))
    {
        Course.Visit(Next);
        UpdateCoursePresentation();
        if (BeaconChime)
        {
            UGameplayStatics::PlaySoundAtLocation(this, BeaconChime, Checkpoints[Next]);
        }
        SaveCourse();
    }
    if (FVector::DistSquared(Position, Finish) <= FMath::Square(VisitRadius) && Course.Finish())
    {
        FinishedAt = GetWorld()->GetTimeSeconds();
        SaveCourse();
    }
}

void ABeaconRunGameMode::ResetCourse(APawn* Pawn)
{
    Course.Reset();
    StartedAt = GetWorld()->GetTimeSeconds();
    if (GetNetMode() == NM_Standalone)
    {
        UGameplayStatics::DeleteGameInSlot(SaveSlot, 0);
    }
    UpdateCoursePresentation();
    if (auto* Runner = Cast<ABeaconRunPawn>(Pawn))
    {
        Runner->GetCharacterMovement()->StopMovementImmediately();
        Runner->SetActorLocation(StartPosition, false, nullptr, ETeleportType::TeleportPhysics);
        if (auto* Controller = Runner->GetController())
        {
            Controller->SetControlRotation(FRotator::ZeroRotator);
        }
    }
}

double ABeaconRunGameMode::ElapsedSeconds() const
{
    return (Course.IsFinished() ? FinishedAt : GetWorld()->GetTimeSeconds()) - StartedAt;
}

void ABeaconRunGameMode::UpdateCoursePresentation()
{
    for (int32 Index = 0; Index < BeaconMeshes.Num(); ++Index)
    {
        if (AStaticMeshActor* Beacon = BeaconMeshes[Index])
        {
            Beacon->SetActorHiddenInGame(Index < Course.Completed());
        }
    }
    if (ExitGate)
    {
        ExitGate->SetActorHiddenInGame(Course.IsExitUnlocked());
        ExitGate->SetActorEnableCollision(!Course.IsExitUnlocked());
    }
}

FVector ABeaconRunGameMode::ResumePosition() const
{
    if (Course.IsFinished())
    {
        return Finish;
    }
    return Course.Completed() > 0 ? Checkpoints[Course.Completed() - 1] + FVector(0, 0, 45) : StartPosition;
}

void ABeaconRunGameMode::LoadCourse()
{
    if (GetNetMode() != NM_Standalone || !UGameplayStatics::DoesSaveGameExist(SaveSlot, 0))
    {
        return;
    }
    const auto* Saved = Cast<UBeaconRunSave>(UGameplayStatics::LoadGameFromSlot(SaveSlot, 0));
    if (Saved && FMath::IsFinite(Saved->ElapsedSeconds) && Saved->ElapsedSeconds >= 0.0 &&
        Course.Restore(Saved->CompletedBeacons, Saved->bFinished))
    {
        const double Now = GetWorld()->GetTimeSeconds();
        StartedAt = Now - Saved->ElapsedSeconds;
        FinishedAt = Course.IsFinished() ? Now : 0.0;
    }
}

void ABeaconRunGameMode::SaveCourse() const
{
    if (GetNetMode() != NM_Standalone)
    {
        return;
    }
    auto* Saved = NewObject<UBeaconRunSave>();
    Saved->CompletedBeacons = Course.Completed();
    Saved->bFinished = Course.IsFinished();
    Saved->ElapsedSeconds = ElapsedSeconds();
    if (!UGameplayStatics::SaveGameToSlot(Saved, SaveSlot, 0))
    {
        UE_LOG(LogTemp, Warning, TEXT("Beacon Run could not save checkpoint %d."), Saved->CompletedBeacons);
    }
}

AStaticMeshActor* ABeaconRunGameMode::AddShape(UStaticMesh* Mesh, FVector Location, FVector Scale, bool bCollides)
{
    auto* Shape = GetWorld()->SpawnActor<AStaticMeshActor>(Location, FRotator::ZeroRotator);
    if (Shape)
    {
        auto* Component = Shape->GetStaticMeshComponent();
        Component->SetMobility(EComponentMobility::Movable);
        Component->SetStaticMesh(Mesh);
        Component->SetCollisionProfileName(bCollides ? TEXT("BlockAll") : TEXT("NoCollision"));
        Shape->SetActorScale3D(Scale);
    }
    return Shape;
}
