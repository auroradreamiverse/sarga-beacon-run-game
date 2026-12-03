#include "BeaconRunHud.h"

#include "BeaconRunGameMode.h"
#include "Engine/World.h"

void ABeaconRunHud::DrawHUD()
{
    Super::DrawHUD();
    const auto* Mode = GetWorld()->GetAuthGameMode<ABeaconRunGameMode>();
    if (!Mode)
    {
        return;
    }
    const FString Status = Mode->IsFinished()
        ? FString::Printf(TEXT("Course complete   %.2f s"), Mode->ElapsedSeconds())
        : FString::Printf(TEXT("Beacons  %d / %d    %.2f s"), Mode->CompletedBeacons(), Mode->BeaconCount(), Mode->ElapsedSeconds());
    DrawText(Status, FLinearColor::White, 28, 24, nullptr, 1.6f);
    DrawText(TEXT("WASD to move   Mouse to look   Space to jump   R to restart"),
        FLinearColor(0.8f, 0.9f, 1.0f), 28, 60);
}
