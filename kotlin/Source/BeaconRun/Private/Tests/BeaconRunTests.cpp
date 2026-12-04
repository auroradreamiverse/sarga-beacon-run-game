#include "../../BeaconCourse.h"
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS

#include "../../BeaconRunGameMode.h"
#include "../../BeaconRunGameState.h"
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

#if WITH_EDITOR

#include "Editor/EditorEngine.h"
#include "Settings/LevelEditorPlaySettings.h"
#include "Tests/AutomationEditorCommon.h"
#include "UObject/StrongObjectPtr.h"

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
    if (!TestTrue(TEXT("Saved checkpoint can be written"), UGameplayStatics::SaveGameToSlot(Saved, Slot, 0)))
    {
        return false;
    }

    auto* Settings = NewObject<ULevelEditorPlaySettings>();
    Settings->SetPlayNetMode(EPlayNetMode::PIE_Standalone);
    Settings->SetRunUnderOneProcess(true);
    Settings->SetPlayNumberOfClients(1);
    Settings->bLaunchSeparateServer = false;
    const auto OwnedSettings = MakeShared<TStrongObjectPtr<ULevelEditorPlaySettings>>(Settings);
    ADD_LATENT_AUTOMATION_COMMAND(FEndPlayMapCommand());
    ADD_LATENT_AUTOMATION_COMMAND(FEditorLoadMap(TEXT("/Game/Maps/BeaconCourse")));
    ADD_LATENT_AUTOMATION_COMMAND(FFunctionLatentCommand([OwnedSettings]
    {
        FRequestPlaySessionParams Play;
        Play.EditorPlaySettings = OwnedSettings->Get();
        GEditor->RequestPlaySession(Play);
        GEditor->StartQueuedPlaySessionRequest();
        return true;
    }));

    ADD_LATENT_AUTOMATION_COMMAND(FFunctionLatentCommand([this, Slot, Deadline = 0.0]() mutable
    {
        const double Now = FPlatformTime::Seconds();
        if (Deadline == 0.0) Deadline = Now + 10.0;
        UWorld* World = nullptr;
        for (const FWorldContext& Context : GEngine->GetWorldContexts())
        {
            UWorld* Candidate = Context.World();
            if (Context.WorldType == EWorldType::PIE && Candidate && Candidate->GetNetMode() == NM_Standalone &&
                UGameplayStatics::GetCurrentLevelName(Candidate) == TEXT("BeaconCourse"))
            {
                World = Candidate;
                break;
            }
        }
        auto* Player = World ? World->GetFirstPlayerController() : nullptr;
        auto* Mode = World ? World->GetAuthGameMode<ABeaconRunGameMode>() : nullptr;
        auto* Pawn = Player ? Cast<ABeaconRunPawn>(Player->GetPawn()) : nullptr;
        auto* Hud = Player ? Cast<ABeaconRunHud>(Player->GetHUD()) : nullptr;
        if (!World || !World->HasBegunPlay() || !Mode || !Pawn || !Hud)
        {
            if (Now < Deadline) return false;
            TestNotNull(TEXT("The authored course opens in the game world"), World);
            TestTrue(TEXT("The course begins play"), World && World->HasBegunPlay());
            TestNotNull(TEXT("The course has a game mode"), Mode);
            TestNotNull(TEXT("The runner is possessed"), Pawn);
            TestNotNull(TEXT("The runner has the course HUD"), Hud);
            UGameplayStatics::DeleteGameInSlot(Slot, 0);
            return true;
        }
        TestEqual(TEXT("Opening the course resumes the saved checkpoint"), Mode->CompletedBeacons(), 1);
        TestTrue(TEXT("The elapsed timer resumes"), Mode->ElapsedSeconds() >= 12.5);
        TestEqual(TEXT("The player resumes at the first beacon"), Pawn->GetActorLocation().X, 400.0);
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
        return true;
    }));
    ADD_LATENT_AUTOMATION_COMMAND(FEndPlayMapCommand());
    return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(
    FBeaconMultiplayerCourseTest,
    "BeaconRun.Gameplay.MultiplayerCourse",
    EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)

bool FBeaconMultiplayerCourseTest::RunTest(const FString& Parameters)
{
    auto* Settings = NewObject<ULevelEditorPlaySettings>();
    Settings->SetPlayNetMode(EPlayNetMode::PIE_Client);
    Settings->SetRunUnderOneProcess(true);
    Settings->SetPlayNumberOfClients(1);
    Settings->bLaunchSeparateServer = false;
    const auto OwnedSettings = MakeShared<TStrongObjectPtr<ULevelEditorPlaySettings>>(Settings);
    ADD_LATENT_AUTOMATION_COMMAND(FEndPlayMapCommand());
    ADD_LATENT_AUTOMATION_COMMAND(FEditorLoadMap(TEXT("/Game/Maps/BeaconCourse")));
    ADD_LATENT_AUTOMATION_COMMAND(FFunctionLatentCommand([OwnedSettings]
    {
        FRequestPlaySessionParams Play;
        Play.EditorPlaySettings = OwnedSettings->Get();
        GEditor->RequestPlaySession(Play);
        GEditor->StartQueuedPlaySessionRequest();
        return true;
    }));

    ADD_LATENT_AUTOMATION_COMMAND(FFunctionLatentCommand([this, Phase = 0, Deadline = 0.0]() mutable
    {
        if (Deadline == 0.0)
        {
            Deadline = FPlatformTime::Seconds() + 10.0;
        }
        if (FPlatformTime::Seconds() >= Deadline)
        {
            AddError(FString::Printf(TEXT("Server and client did not reach replicated course phase %d."), Phase));
            return true;
        }

        UWorld* Server = nullptr;
        UWorld* Client = nullptr;
        for (const FWorldContext& Context : GEngine->GetWorldContexts())
        {
            UWorld* World = Context.World();
            if (Context.WorldType == EWorldType::PIE && World)
            {
                if (World->GetNetMode() == NM_DedicatedServer) Server = World;
                if (World->GetNetMode() == NM_Client) Client = World;
            }
        }
        auto* Mode = Server ? Server->GetAuthGameMode<ABeaconRunGameMode>() : nullptr;
        auto* Remote = Server ? Server->GetFirstPlayerController() : nullptr;
        auto* Local = Client ? Client->GetFirstPlayerController() : nullptr;
        const auto* State = Client ? Client->GetGameState<ABeaconRunGameState>() : nullptr;
        if (!Mode || !State || !Remote || !Remote->GetPawn() || !Local || !Local->GetPawn() || !State->HasMatchStarted())
        {
            return false;
        }

        auto GateBlocks = [Client]
        {
            FHitResult Hit;
            return Client->LineTraceSingleByChannel(Hit, FVector(1450, 0, 110), FVector(1750, 0, 110), ECC_Visibility);
        };
        if (Phase == 0)
        {
            TestNotNull(TEXT("The network client has a course HUD"), Cast<ABeaconRunHud>(Local->GetHUD()));
            TestTrue(TEXT("The client starts with exit collision"), GateBlocks());
        }
        if (Phase < BeaconCourseLayout::BeaconCount)
        {
            if (State->CompletedBeacons() != Phase) return false;
            Remote->GetPawn()->SetActorLocation(BeaconCourseLayout::Checkpoints[Phase], false, nullptr, ETeleportType::TeleportPhysics);
            Mode->Tick(0.0f);
            TestEqual(TEXT("The server accepted the remote player's checkpoint"), Mode->CompletedBeacons(), Phase + 1);
            ++Phase;
            return false;
        }
        if (Phase == BeaconCourseLayout::BeaconCount)
        {
            if (!State->IsExitUnlocked()) return false;
            TestFalse(TEXT("The replicated state removes the client gate collision"), GateBlocks());
            Remote->GetPawn()->SetActorLocation(BeaconCourseLayout::Finish, false, nullptr, ETeleportType::TeleportPhysics);
            Mode->Tick(0.0f);
            TestTrue(TEXT("The server completed the course"), Mode->IsFinished());
            ++Phase;
            return false;
        }
        if (!State->IsFinished()) return false;
        TestTrue(TEXT("The client and server show the same finish time"),
            FMath::IsNearlyEqual(State->ElapsedSeconds(), Mode->ElapsedSeconds()));
        return true;
    }));
    ADD_LATENT_AUTOMATION_COMMAND(FEndPlayMapCommand());
    return true;
}

#endif

#endif
