#pragma once

#include "GameFramework/HUD.h"
#include "BeaconRunHud.generated.h"

UCLASS()
class ABeaconRunHud : public AHUD
{
    GENERATED_BODY()

public:
    void DrawHUD() override;
};
