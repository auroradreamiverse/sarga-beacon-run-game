using UnrealBuildTool;

public class BeaconRunEditorTarget : TargetRules
{
    public BeaconRunEditorTarget(TargetInfo Target) : base(Target)
    {
        Type = TargetType.Editor;
        DefaultBuildSettings = BuildSettingsVersion.Latest;
        ExtraModuleNames.AddRange(new[] { "BeaconRun", "BeaconRunEditor" });
    }
}
