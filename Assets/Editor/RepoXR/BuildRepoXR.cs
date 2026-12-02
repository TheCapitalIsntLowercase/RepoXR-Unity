using System;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEditor.AddressableAssets;
using UnityEditor.AddressableAssets.Settings;
using UnityEditor.Build.Reporting;
using UnityEngine;

namespace RepoXR.Editor
{
    /// <summary>
    /// Batch-mode build of everything RepoXR ships from this project:
    /// the "repoxrassets" bundle, the Addressables (binary catalog), and the Unity 6 XR runtime
    /// (managed XR packages, UnityOpenXR.dll, openxr_loader.dll, subsystem manifest) taken from a throwaway player build.
    ///
    /// Unity.exe -batchmode -quit -projectPath . -executeMethod RepoXR.Editor.BuildRepoXR.BuildAll -repoxrOut &lt;dir&gt;
    /// </summary>
    public static class BuildRepoXR
    {
        private const BuildTarget Target = BuildTarget.StandaloneWindows64;

        // XR runtime pieces the game does not ship itself
        private static readonly string[] XRAssemblies =
        {
            "Unity.XR.CoreUtils.dll",
            "Unity.XR.Interaction.Toolkit.dll",
            "Unity.XR.Management.dll",
            "Unity.XR.OpenXR.dll",
            // XRI 3 still references these legacy helpers; without them XRRayInteractor fails to load
            "UnityEngine.SpatialTracking.dll",
            "UnityEngine.XR.LegacyInputHelpers.dll"
        };

        public static void BuildAll()
        {
            var output = Path.GetFullPath(ArgValue("-repoxrOut") ?? "Build/RepoXR");
            Debug.Log($"[BuildRepoXR] Output: {output}");

            if (Directory.Exists(output))
                Directory.Delete(output, true);
            Directory.CreateDirectory(output);

            EditorUserBuildSettings.SwitchActiveBuildTarget(BuildTargetGroup.Standalone, Target);

            WristTerminalImporter.Build();
            BuildBundle(output);
            BuildAddressables(output);
            BuildXRRuntime(output);

            Debug.Log("[BuildRepoXR] Done");
        }

        private static void BuildBundle(string output)
        {
            var temp = Path.GetFullPath("Build/Bundles");
            Directory.CreateDirectory(temp);

            var manifest = BuildPipeline.BuildAssetBundles(temp, BuildAssetBundleOptions.ChunkBasedCompression, Target);
            if (manifest == null || !manifest.GetAllAssetBundles().Contains("repoxrassets"))
                throw new Exception("Asset bundle build failed or produced no 'repoxrassets'");

            File.Copy(Path.Combine(temp, "repoxrassets"), Path.Combine(output, "repoxrassets"), true);
        }

        private static void BuildAddressables(string output)
        {
            var settings = AddressableAssetSettingsDefaultObject.Settings;
            if (settings.EnableJsonCatalog)
                throw new Exception("JSON catalog is enabled; R.E.P.O.'s Addressables only read binary catalogs");

            AddressableAssetSettings.CleanPlayerContent();
            AddressableAssetSettings.BuildPlayerContent(out var result);
            if (!string.IsNullOrEmpty(result.Error))
                throw new Exception($"Addressables build failed: {result.Error}");

            // Local build path of the active profile: Addressables/Output/[BuildTarget]
            var built = Path.GetFullPath(Path.Combine("Addressables/Output", Target.ToString()));
            CopyDirectory(built, Path.Combine(output, "Addressables"));
        }

        private static void BuildXRRuntime(string output)
        {
            var playerDir = Path.GetFullPath("Build/XRPlayer");
            var report = BuildPipeline.BuildPlayer(new BuildPlayerOptions
            {
                scenes = EditorBuildSettings.scenes.Where(s => s.enabled).Select(s => s.path).Take(1).ToArray(),
                locationPathName = Path.Combine(playerDir, "XRPlayer.exe"),
                target = Target,
                options = BuildOptions.None
            });

            if (report.summary.result != BuildResult.Succeeded)
                throw new Exception($"XR player build failed: {report.summary.result}");

            var data = Path.Combine(playerDir, "XRPlayer_Data");
            var deps = Path.Combine(output, "RuntimeDeps");
            Directory.CreateDirectory(deps);

            foreach (var asm in XRAssemblies)
                File.Copy(Path.Combine(data, "Managed", asm), Path.Combine(deps, asm), true);

            foreach (var native in new[] { "UnityOpenXR.dll", "openxr_loader.dll" })
                File.Copy(Path.Combine(data, "Plugins", "x86_64", native), Path.Combine(deps, native), true);

            File.Copy(Path.Combine(data, "UnitySubsystems", "UnityOpenXR", "UnitySubsystemsManifest.json"),
                Path.Combine(deps, "UnitySubsystemsManifest.json"), true);
        }

        private static void CopyDirectory(string from, string to)
        {
            if (!Directory.Exists(from))
                throw new DirectoryNotFoundException(from);

            Directory.CreateDirectory(to);
            foreach (var file in Directory.GetFiles(from, "*", SearchOption.AllDirectories))
            {
                var target = Path.Combine(to, Path.GetRelativePath(from, file));
                Directory.CreateDirectory(Path.GetDirectoryName(target)!);
                File.Copy(file, target, true);
            }
        }

        private static string ArgValue(string name)
        {
            var args = Environment.GetCommandLineArgs();
            var i = Array.IndexOf(args, name);
            return i >= 0 && i + 1 < args.Length ? args[i + 1] : null;
        }
    }
}
