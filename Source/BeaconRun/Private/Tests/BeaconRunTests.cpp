#include "../../BeaconCourse.h"
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS

#include "../../BeaconRunGameMode.h"
#include "../../BeaconRunHud.h"
#include "../../BeaconRunPawn.h"
#include "../../BeaconRunSave.h"
#include "Camera/CameraComponent.h"
#include "Components/InputComponent.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Tests/AutomationCommon.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(
    FBeaconCourseOrderTest,
    "BeaconRun.Gameplay.CheckpointOrder",
    EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)

bool FBeaconCourseOrderTest::RunTest(const FString& Parameters)
{
    FBeaconCourse Course(3);
    TestFalse(TEXT("The exit opens only after all beacons"), Course.Finish());
    TestFalse(TEXT("Visiting the second beacon first does not count"), Course.Visit(1));
    TestTrue(TEXT("The first beacon counts"), Course.Visit(0));
    TestFalse(TEXT("The same beacon cannot be collected again"), Course.Visit(0));
    TestTrue(TEXT("The second beacon counts"), Course.Visit(1));
    TestTrue(TEXT("The third beacon counts"), Course.Visit(2));
    TestTrue(TEXT("The exit opens"), Course.Finish());
    TestFalse(TEXT("Finishing twice does not score a second result"), Course.Finish());
    Course.Reset();
    TestEqual(TEXT("Restart clears progress"), Course.Completed(), 0);
    TestFalse(TEXT("Restart locks the exit again"), Course.Finish());
    return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(
    FBeaconCourseWorldTest,
    "BeaconRun.Gameplay.CourseWorld",
    EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)

bool FBeaconCourseWorldTest::RunTest(const FString& Parameters)
{
    const FString Slot = TEXT("BeaconRunCourse");
    auto* Saved = NewObject<UBeaconRunSave>();
    Saved->CompletedBeacons = 1;
    Saved->ElapsedSeconds = 12.5;
    if (!TestTrue(TEXT("Saved checkpoint can be written"), UGameplayStatics::SaveGameToSlot(Saved, Slot, 0)) ||
        !TestTrue(TEXT("The authored course opens in the game world"), AutomationOpenMap(TEXT("/Game/Maps/BeaconCourse"), true)))
    {
        return false;
    }

    ADD_LATENT_AUTOMATION_COMMAND(FDelayedFunctionLatentCommand([this, Slot]
    {
        auto* World = AutomationCommon::GetAnyGameWorld();
        auto* Player = World ? World->GetFirstPlayerController() : nullptr;
        auto* Mode = World ? World->GetAuthGameMode<ABeaconRunGameMode>() : nullptr;
        auto* Pawn = Player ? Cast<ABeaconRunPawn>(Player->GetPawn()) : nullptr;
        if (!TestNotNull(TEXT("The course has a game mode"), Mode) || !TestNotNull(TEXT("The runner is possessed"), Pawn))
        {
            UGameplayStatics::DeleteGameInSlot(Slot, 0);
            return;
        }
        TestEqual(TEXT("Opening the course resumes the saved checkpoint"), Mode->CompletedBeacons(), 1);
        TestTrue(TEXT("The elapsed timer resumes"), Mode->ElapsedSeconds() >= 12.5);
        TestEqual(TEXT("The player resumes at the first beacon"), Pawn->GetActorLocation().X, 400.0);
        TestNotNull(TEXT("The runner has the course HUD"), Cast<ABeaconRunHud>(Player->GetHUD()));
        const auto* Camera = Pawn->FindComponentByClass<UCameraComponent>();
        TestTrue(TEXT("The camera follows player look input"), Camera && Camera->bUsePawnControlRotation);

        Mode->ResetCourse(Pawn);
        auto* Input = Pawn->FindComponentByClass<UInputComponent>();
        if (TestNotNull(TEXT("The runner binds input"), Input))
        {
            for (const FInputAxisBinding& Binding : Input->AxisBindings)
            {
                if (Binding.AxisName == TEXT("MoveForward"))
                {
                    Binding.AxisDelegate.Execute(1.0f);
                    break;
                }
            }
            TestTrue(TEXT("Forward input moves in the direction of the camera"), Pawn->ConsumeMovementInputVector().X > 0);
        }

        auto GateBlocks = [World]
        {
            FHitResult Hit;
            return World->LineTraceSingleByChannel(Hit, FVector(1450, 0, 110), FVector(1750, 0, 110), ECC_Visibility);
        };
        auto Visit = [Mode, Pawn](FVector Point)
        {
            Pawn->SetActorLocation(Point, false, nullptr, ETeleportType::TeleportPhysics);
            Mode->Tick(0.0f);
        };
        TestTrue(TEXT("The exit gate blocks the route at the start"), GateBlocks());
        Visit(FVector(830, 230, 108));
        TestEqual(TEXT("Skipping the first checkpoint does not count"), Mode->CompletedBeacons(), 0);
        Visit(FVector(400, 0, 108));
        Visit(FVector(830, 230, 108));
        Visit(FVector(1250, -180, 108));
        TestEqual(TEXT("All three checkpoints are collected"), Mode->CompletedBeacons(), 3);
        TestTrue(TEXT("Collecting the third beacon opens the exit"), Mode->IsExitUnlocked());
        TestFalse(TEXT("The open gate no longer blocks the exit"), GateBlocks());
        Visit(FVector(1700, 0, 110));
        TestTrue(TEXT("Reaching the open exit completes the course"), Mode->IsFinished());
        const auto* Completed = Cast<UBeaconRunSave>(UGameplayStatics::LoadGameFromSlot(Slot, 0));
        TestTrue(TEXT("Completing the course saves its result"), Completed && Completed->bFinished && Completed->CompletedBeacons == 3);
        Mode->ResetCourse(Pawn);
        TestFalse(TEXT("Restart clears the saved course"), UGameplayStatics::DoesSaveGameExist(Slot, 0));
    }));
    return true;
}

#endif
