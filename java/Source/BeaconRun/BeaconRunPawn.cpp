#include "BeaconRunPawn.h"

#include "BeaconRunGameMode.h"
#include "Camera/CameraComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/InputComponent.h"
#include "Engine/World.h"

ABeaconRunPawn::ABeaconRunPawn()
{
    bUseControllerRotationYaw = true;
    auto* Camera = CreateDefaultSubobject<UCameraComponent>(TEXT("PlayerCamera"));
    Camera->SetupAttachment(GetCapsuleComponent());
    Camera->SetRelativeLocation(FVector(0, 0, 62));
    Camera->bUsePawnControlRotation = true;
}

void ABeaconRunPawn::SetupPlayerInputComponent(UInputComponent* Input)
{
    Super::SetupPlayerInputComponent(Input);
    Input->BindAxis(TEXT("MoveForward"), this, &ABeaconRunPawn::MoveForward);
    Input->BindAxis(TEXT("MoveRight"), this, &ABeaconRunPawn::MoveRight);
    Input->BindAxis(TEXT("Turn"), this, &APawn::AddControllerYawInput);
    Input->BindAxis(TEXT("LookUp"), this, &APawn::AddControllerPitchInput);
    Input->BindAction(TEXT("Jump"), IE_Pressed, this, &ACharacter::Jump);
    Input->BindAction(TEXT("Jump"), IE_Released, this, &ACharacter::StopJumping);
    Input->BindAction(TEXT("RestartCourse"), IE_Pressed, this, &ABeaconRunPawn::RestartCourse);
}

void ABeaconRunPawn::MoveForward(float Value)
{
    AddMovementInput(GetActorForwardVector(), Value);
}

void ABeaconRunPawn::MoveRight(float Value)
{
    AddMovementInput(GetActorRightVector(), Value);
}

void ABeaconRunPawn::RestartCourse()
{
    if (auto* Mode = GetWorld()->GetAuthGameMode<ABeaconRunGameMode>())
    {
        Mode->ResetCourse(this);
    }
}
