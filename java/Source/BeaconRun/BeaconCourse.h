#pragma once

#include "CoreMinimal.h"

class FBeaconCourse
{
public:
    explicit FBeaconCourse(int32 InCount) : CheckpointCount(InCount) {}

    bool Visit(int32 Index)
    {
        if (bFinished || Index != NextCheckpoint || NextCheckpoint >= CheckpointCount)
        {
            return false;
        }
        ++NextCheckpoint;
        return true;
    }

    bool Finish()
    {
        if (bFinished || !IsExitUnlocked())
        {
            return false;
        }
        bFinished = true;
        return true;
    }

    void Reset()
    {
        NextCheckpoint = 0;
        bFinished = false;
    }

    bool Restore(int32 CompletedCheckpoints, bool bWasFinished)
    {
        if (CompletedCheckpoints < 0 || CompletedCheckpoints > CheckpointCount ||
            (bWasFinished && CompletedCheckpoints != CheckpointCount))
        {
            return false;
        }
        NextCheckpoint = CompletedCheckpoints;
        bFinished = bWasFinished;
        return true;
    }

    bool IsExitUnlocked() const { return NextCheckpoint == CheckpointCount; }
    int32 Completed() const { return NextCheckpoint; }
    bool IsFinished() const { return bFinished; }

private:
    int32 CheckpointCount;
    int32 NextCheckpoint = 0;
    bool bFinished = false;
};
