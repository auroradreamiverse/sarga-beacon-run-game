#include "BeaconRunGameMode.h"

#include "BeaconRunGameState.h"
#include "BeaconRunHud.h"
#include "BeaconRunPawn.h"
#include "BeaconRunSave.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"

using namespace BeaconCourseLayout;

namespace
{
constexpr TCHAR SaveSlot[] = TEXT("BeaconRunCourse");
}

ABeaconRunGameMode::ABeaconRunGameMode()
{
    DefaultPawnClass = ABeaconRunPawn::StaticClass();
    HUDClass = ABeaconRunHud::StaticClass();
    GameStateClass = ABeaconRunGameState::StaticClass();
    PrimaryActorTick.bCanEverTick = true;
}

void ABeaconRunGameMode::StartPlay()
{
    Super::StartPlay();

    StartedAt = GetWorld()->GetTimeSeconds();
    LoadCourse();
    PublishProgress();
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
    if (Course.IsFinished())
    {
        return;
    }

    const int32 Next = Course.Completed();
    bool bCheckpointReached = false;
    bool bExitReached = false;
    for (auto Player = GetWorld()->GetPlayerControllerIterator(); Player; ++Player)
    {
        const APlayerController* Controller = Player->Get();
        const APawn* Pawn = Controller ? Controller->GetPawn() : nullptr;
        if (Pawn)
        {
            const FVector Position = Pawn->GetActorLocation();
            bCheckpointReached |= Next < BeaconCount() &&
                FVector::DistSquared(Position, Checkpoints[Next]) <= FMath::Square(VisitRadius);
            bExitReached |= FVector::DistSquared(Position, Finish) <= FMath::Square(VisitRadius);
        }
    }
    if (bCheckpointReached)
    {
        Course.Visit(Next);
    }
    const bool bFinished = bExitReached && Course.Finish();
    if (bFinished)
    {
        FinishedAt = GetWorld()->GetTimeSeconds();
    }
    if (bCheckpointReached || bFinished)
    {
        PublishProgress();
        SaveCourse();
    }
}

void ABeaconRunGameMode::ResetCourse(APawn* Pawn)
{
    if (GetNetMode() != NM_Standalone)
    {
        return;
    }
    Course.Reset();
    StartedAt = GetWorld()->GetTimeSeconds();
    FinishedAt = 0.0;
    UGameplayStatics::DeleteGameInSlot(SaveSlot, 0);
    PublishProgress();
    if (auto* Runner = Cast<ABeaconRunPawn>(Pawn))
    {
        Runner->GetCharacterMovement()->StopMovementImmediately();
        Runner->SetActorLocation(PlayerStartLocation, false, nullptr, ETeleportType::TeleportPhysics);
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

void ABeaconRunGameMode::PublishProgress() const
{
    GetGameState<ABeaconRunGameState>()->PublishProgress(Course.Completed(), Course.IsFinished(), StartedAt, FinishedAt);
}

FVector ABeaconRunGameMode::ResumePosition() const
{
    if (Course.IsFinished())
    {
        return Finish;
    }
    return Course.Completed() > 0 ? Checkpoints[Course.Completed() - 1] + FVector(0, 0, 45) : PlayerStartLocation;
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
