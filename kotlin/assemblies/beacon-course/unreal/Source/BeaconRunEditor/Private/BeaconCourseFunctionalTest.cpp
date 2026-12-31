#include "BeaconCourseFunctionalTest.h"

#include "BeaconRunGameMode.h"
#include "Engine/World.h"
#include "GameFramework/Pawn.h"
#include "Kismet/GameplayStatics.h"

ABeaconCourseFunctionalTest::ABeaconCourseFunctionalTest()
{
    PrimaryActorTick.bCanEverTick = true;
    TimeLimit = 5.0f;
}

void ABeaconCourseFunctionalTest::StartTest()
{
    Super::StartTest();
    Course = GetWorld()->GetAuthGameMode<ABeaconRunGameMode>();
    Runner = UGameplayStatics::GetPlayerPawn(this, 0);
    if (!Course || !Runner)
    {
        FinishTest(EFunctionalTestResult::Failed, TEXT("The functional map did not start a Beacon Run player."));
        return;
    }

    AddTickPrerequisiteActor(Course);
    Course->ResetCourse(Runner);
    if (!AssertTrue(GateBlocks(), TEXT("The gate has collision before collecting any beacon."), this))
    {
        FinishTest(EFunctionalTestResult::Failed, TEXT("The exit gate began open."));
        return;
    }
    ExpectedCheckpointCount = 0;
    MoveRunner(BeaconCourseLayout::Checkpoints[1]);
}

void ABeaconCourseFunctionalTest::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    if (!IsRunning())
    {
        return;
    }
    if (!AssertTrue(Course->CompletedBeacons() == ExpectedCheckpointCount,
        TEXT("Only the next checkpoint advances the course."), this))
    {
        FinishTest(EFunctionalTestResult::Failed, TEXT("Unexpected checkpoint progress."));
        return;
    }

    if (ExpectedCheckpointCount < BeaconCourseLayout::BeaconCount)
    {
        MoveRunner(BeaconCourseLayout::Checkpoints[ExpectedCheckpointCount++]);
        return;
    }

    if (!Course->IsFinished())
    {
        if (!AssertTrue(Course->IsExitUnlocked() && !GateBlocks(), TEXT("The third beacon removes exit collision."), this))
        {
            FinishTest(EFunctionalTestResult::Failed, TEXT("The exit gate stayed closed."));
            return;
        }
        MoveRunner(BeaconCourseLayout::Finish);
        return;
    }

    Course->ResetCourse(Runner);
    FinishTest(EFunctionalTestResult::Succeeded, TEXT("Ordered checkpoints opened the gate and the runner finished."));
}

bool ABeaconCourseFunctionalTest::GateBlocks() const
{
    FHitResult Hit;
    FCollisionQueryParams Query;
    Query.AddIgnoredActor(Runner);
    return GetWorld()->LineTraceSingleByChannel(Hit, FVector(1450, 0, 110), FVector(1750, 0, 110), ECC_Visibility, Query);
}

void ABeaconCourseFunctionalTest::MoveRunner(FVector Point) const
{
    Runner->SetActorLocation(Point, false, nullptr, ETeleportType::TeleportPhysics);
}
