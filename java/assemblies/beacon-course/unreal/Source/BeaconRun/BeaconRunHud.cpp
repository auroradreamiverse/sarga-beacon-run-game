#include "BeaconRunHud.h"

#include "BeaconRunGameState.h"
#include "Engine/World.h"

void ABeaconRunHud::DrawHUD()
{
    Super::DrawHUD();
    const auto* State = GetWorld()->GetGameState<ABeaconRunGameState>();
    if (!State)
    {
        return;
    }
    const FString Status = State->IsFinished()
        ? FString::Printf(TEXT("Course complete   %.2f s"), State->ElapsedSeconds())
        : FString::Printf(TEXT("Beacons  %d / %d    %.2f s"), State->CompletedBeacons(), BeaconCourseLayout::BeaconCount, State->ElapsedSeconds());
    DrawText(Status, FLinearColor::White, 28, 24, nullptr, 1.6f);
    if (State->IsExitUnlocked() && !State->IsFinished())
    {
        DrawText(TEXT("Exit open"), FLinearColor(0.35f, 0.85f, 0.52f), 28, 90);
    }
    DrawText(GetNetMode() == NM_Standalone
        ? TEXT("WASD to move   Mouse to look   Space to jump   R to restart")
        : TEXT("WASD to move   Mouse to look   Space to jump"),
        FLinearColor(0.8f, 0.9f, 1.0f), 28, 60);
}
