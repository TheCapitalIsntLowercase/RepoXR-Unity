using System.IO;
using UnityEditor;
using UnityEngine;

namespace RepoXR.Editor
{
    /// <summary>
    /// Builds the "Wrist Terminal" prefab from Blender/out (see Blender/wrist_terminal.py): copies the FBX and palette
    /// into Assets/Models/WristTerminal, gives it the bundled Hurtable shader with point-filtered palette texture
    /// (R.E.P.O.'s low-res look), and adds the prefab to the repoxrassets bundle.
    /// </summary>
    public static class WristTerminalImporter
    {
        private const string Source = "Blender/out";
        private const string Folder = "Assets/Models/WristTerminal";
        private const string Prefab = Folder + "/Wrist Terminal.prefab";
        private const string Bundle = "repoxrassets";

        [MenuItem("RepoXR/Rebuild Wrist Terminal")]
        public static void Build()
        {
            if (!File.Exists(Path.Combine(Source, "WristTerminal.fbx")))
            {
                Debug.Log("[WristTerminal] Blender/out/WristTerminal.fbx missing, keeping the existing prefab");
                return;
            }

            Directory.CreateDirectory(Folder);
            File.Copy(Path.Combine(Source, "WristTerminal.fbx"), Folder + "/WristTerminal.fbx", true);
            File.Copy(Path.Combine(Source, "WristTerminal_Albedo.png"), Folder + "/WristTerminal_Albedo.png", true);
            AssetDatabase.Refresh();

            var texImporter = (TextureImporter)AssetImporter.GetAtPath(Folder + "/WristTerminal_Albedo.png");
            texImporter.filterMode = FilterMode.Point;
            texImporter.mipmapEnabled = false;
            texImporter.textureCompression = TextureImporterCompression.Uncompressed;
            texImporter.SaveAndReimport();

            var modelImporter = (ModelImporter)AssetImporter.GetAtPath(Folder + "/WristTerminal.fbx");
            modelImporter.materialImportMode = ModelImporterMaterialImportMode.None;
            modelImporter.importAnimation = false;
            modelImporter.importCameras = modelImporter.importLights = false;
            modelImporter.SaveAndReimport();

            var shader = AssetDatabase.LoadAssetAtPath<Shader>("Assets/Shaders/Hurtable.shader");
            var matPath = Folder + "/Wrist Terminal.mat";
            var material = AssetDatabase.LoadAssetAtPath<Material>(matPath);
            if (!material)
            {
                material = new Material(shader);
                AssetDatabase.CreateAsset(material, matPath);
            }

            material.shader = shader;
            material.SetTexture("_AlbedoTexture", AssetDatabase.LoadAssetAtPath<Texture2D>(Folder + "/WristTerminal_Albedo.png"));
            material.SetColor("_AlbedoColor", Color.white);
            material.SetFloat("_Smoothness", 0.15f);
            material.SetFloat("_Metallic", 0f);
            material.SetFloat("_TilingX", 1);
            material.SetFloat("_TilingY", 1);
            material.SetFloat("_OffsetX", 0);
            material.SetFloat("_OffsetY", 0);
            EditorUtility.SetDirty(material);

            var model = AssetDatabase.LoadAssetAtPath<GameObject>(Folder + "/WristTerminal.fbx");
            var instance = (GameObject)PrefabUtility.InstantiatePrefab(model);
            instance.name = "Wrist Terminal";
            // The map screen quad gets a dark placeholder; at runtime the map tool's display material replaces it
            var screenPath = Folder + "/Wrist Terminal Screen.mat";
            var screenMaterial = AssetDatabase.LoadAssetAtPath<Material>(screenPath);
            if (!screenMaterial)
            {
                screenMaterial = new Material(shader);
                AssetDatabase.CreateAsset(screenMaterial, screenPath);
            }
            screenMaterial.shader = shader;
            screenMaterial.SetColor("_AlbedoColor", new Color(0.02f, 0.05f, 0.035f));
            screenMaterial.SetFloat("_Smoothness", 0.85f);
            EditorUtility.SetDirty(screenMaterial);

            foreach (var renderer in instance.GetComponentsInChildren<MeshRenderer>())
            {
                renderer.sharedMaterial = renderer.name == "MapScreen" ? screenMaterial : material;
                renderer.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            }

            foreach (var t in instance.GetComponentsInChildren<Transform>())
                t.gameObject.layer = 0;

            var anchor = instance.transform.Find("WristTerminal/ScreenAnchor") ?? instance.transform.Find("ScreenAnchor");
            if (!anchor)
                throw new System.Exception("[WristTerminal] ScreenAnchor missing from the FBX");

            PrefabUtility.SaveAsPrefabAsset(instance, Prefab);
            Object.DestroyImmediate(instance);

            foreach (var path in new[] { Prefab, matPath, screenPath, Folder + "/WristTerminal.fbx", Folder + "/WristTerminal_Albedo.png" })
                AssetImporter.GetAtPath(path).SetAssetBundleNameAndVariant(Bundle, "");

            AssetDatabase.SaveAssets();

            // Axis report for the runtime placement code (Blender: +Y towards hand, +Z out of the wrist)
            var saved = AssetDatabase.LoadAssetAtPath<GameObject>(Prefab);
            var a = saved.transform.Find("WristTerminal/ScreenAnchor") ?? saved.transform.Find("ScreenAnchor");
            Debug.Log($"[WristTerminal] prefab built; anchor localPos={a.localPosition:F4} rootRot={saved.transform.GetChild(0).localEulerAngles} " +
                      $"anchor fwd={a.forward:F2} up={a.up:F2} right={a.right:F2} bounds={saved.GetComponentInChildren<MeshFilter>().sharedMesh.bounds}");
        }
    }
}
