#pragma once

#include "GameFramework/SaveGame.h"
#include "BeaconRunSave.generated.h"

UCLASS()
class UBeaconRunSave : public USaveGame
{
    GENERATED_BODY()

public:
    UPROPERTY(SaveGame)
    int32 CompletedBeacons = 0;

    UPROPERTY(SaveGame)
    bool bFinished = false;

    UPROPERTY(SaveGame)
    double ElapsedSeconds = 0.0;
};
