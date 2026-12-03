using UnrealBuildTool;

public class BeaconRunTarget : TargetRules
{
    public BeaconRunTarget(TargetInfo Target) : base(Target)
    {
        Type = TargetType.Game;
        DefaultBuildSettings = BuildSettingsVersion.Latest;
        ExtraModuleNames.Add("BeaconRun");
    }
}
