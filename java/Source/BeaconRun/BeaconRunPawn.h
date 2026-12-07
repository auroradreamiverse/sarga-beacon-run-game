#pragma once

#include "GameFramework/Character.h"
#include "BeaconRunPawn.generated.h"

UCLASS()
class ABeaconRunPawn : public ACharacter
{
    GENERATED_BODY()

public:
    ABeaconRunPawn();

protected:
    void SetupPlayerInputComponent(UInputComponent* Input) override;

private:
    void MoveForward(float Value);
    void MoveRight(float Value);
    void RestartCourse();
};
