#pragma once

#include "FunctionalTest.h"
#include "BeaconCourseFunctionalTest.generated.h"

class ABeaconRunGameMode;

UCLASS(BlueprintType)
class ABeaconCourseFunctionalTest : public AFunctionalTest
{
    GENERATED_BODY()

public:
    ABeaconCourseFunctionalTest();
    bool IsEditorOnlyLoadedInPIE() const override { return true; }
    void StartTest() override;
    void Tick(float DeltaSeconds) override;

private:
    bool GateBlocks() const;
    void MoveRunner(FVector Point) const;

    UPROPERTY()
    TObjectPtr<ABeaconRunGameMode> Course;

    UPROPERTY()
    TObjectPtr<APawn> Runner;

    int32 ExpectedCheckpointCount = 0;
};
