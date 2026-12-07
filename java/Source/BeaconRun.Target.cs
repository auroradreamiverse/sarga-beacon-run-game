using UnrealBuildTool;

public class BeaconRunTarget : TargetRules
{
    public BeaconRunTarget(TargetInfo Target) : base(Target)
    {
        Type = TargetType.Game;
        DefaultBuildSettings = BuildSettingsVersion.Latest;
        if (Target.Platform == UnrealTargetPlatform.Mac && Target.Configuration == UnrealTargetConfiguration.Development)
        {
            bUsePDBFiles = true;
            MacPlatform.bUseDSYMFiles = true;
        }
        ExtraModuleNames.Add("BeaconRun");
    }
}
