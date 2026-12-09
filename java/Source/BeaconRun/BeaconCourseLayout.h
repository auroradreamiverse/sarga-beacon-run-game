#pragma once

#include "CoreMinimal.h"

namespace BeaconCourseLayout
{
inline const FVector PlayerStartLocation(0, 0, 116);
inline const FVector Finish(1700, 0, 110);
inline const FVector Checkpoints[] = {FVector(400, 0, 108), FVector(830, 230, 108), FVector(1250, -180, 108)};
inline constexpr int32 BeaconCount = UE_ARRAY_COUNT(Checkpoints);
inline constexpr double VisitRadius = 160.0;
}
