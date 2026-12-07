using System.Collections.Generic;
using System.Linq;
using Gauntlet;

namespace BeaconRun;

public sealed class BeaconCourseConfiguration : UnrealTestConfiguration
{
    public override void ApplyToConfig(
        UnrealAppConfig appConfig, UnrealSessionRole role, IEnumerable<UnrealSessionRole> otherRoles)
    {
        base.ApplyToConfig(appConfig, role, otherRoles);
        // The sandboxed packaged app must send logs to Gauntlet through stdout.
        appConfig.CommandLineParams.RemoveParam("log");
    }
}

public sealed class CourseReady : UnrealTestNode<BeaconCourseConfiguration>
{
    private const string CourseMap = "/Game/Maps/BeaconCourse";
    private UnrealLogStreamParser? PlayerLog;
    private bool SawCourseGameMode;

    public CourseReady(UnrealTestContext context) : base(context)
    {
    }

    public override BeaconCourseConfiguration GetConfiguration()
    {
        BeaconCourseConfiguration configuration = base.GetConfiguration();
        configuration.Map = CourseMap;
        configuration.MaxDuration = 45;
        UnrealTestRole player = configuration.RequireRole(UnrealTargetRole.Client);
        player.CommandLineParams.Add("nullrhi");
        player.CommandLineParams.Add("nosound");
        return configuration;
    }

    public override bool StartTest(int pass, int totalPasses)
    {
        PlayerLog = null;
        SawCourseGameMode = false;
        return base.StartTest(pass, totalPasses);
    }

    public override void TickTest()
    {
        base.TickTest();
        if (GetTestStatus() == TestStatus.Complete)
        {
            return;
        }

        if (PlayerLog == null)
        {
            IAppInstance app = TestInstance.RunningRoles.Single().AppInstance;
            PlayerLog = new UnrealLogStreamParser(app.GetLogBufferReader());
        }
        PlayerLog.ReadStream();
        SawCourseGameMode |= PlayerLog.GetLogLinesContaining("Game class is 'BeaconRunGameMode'").Any();
        if (PlayerLog.GetLogLinesContaining("Failed to find object 'StaticMesh /Game/Props/").Any() ||
            PlayerLog.GetLogLinesContaining("Failed to find object 'SoundBase /Game/Audio/BeaconChime").Any())
        {
            ReportError("The staged Beacon Run game is missing its imported mesh or chime.");
            MarkTestComplete();
            SetUnrealTestResult(TestResult.Failed);
            return;
        }
        if (SawCourseGameMode && PlayerLog.GetLogLinesContaining("Load map complete " + CourseMap).Any())
        {
            Log.Info("Beacon Run loaded the packaged course and its game mode.");
            MarkTestComplete();
            SetUnrealTestResult(TestResult.Passed);
        }
    }
}
