using UnrealBuildTool;

public class BeaconRunEditor : ModuleRules
{
    public BeaconRunEditor(ReadOnlyTargetRules Target) : base(Target)
    {
        PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
        PrivateDependencyModuleNames.AddRange(new[] { "Core", "CoreUObject", "Engine", "FunctionalTesting", "BeaconRun" });
        PrivateIncludePaths.Add(System.IO.Path.Combine(ModuleDirectory, "..", "BeaconRun"));
    }
}
