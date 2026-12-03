#include "../../BeaconCourse.h"
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS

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

#endif
