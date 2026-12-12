# Thor dual-screen prototype (experimental)

This branch adds a standalone Android Presentation companion. It is not a second game renderer. Main gameplay, input JNI and Vulkan are unchanged. The UI uses MOCK data, and tapping actions never sends gameplay commands. Existing HUD remains visible.

## Build and test

From this branch, run the usual `./build.sh --lazy` (Docker required). Install the resulting APK. It uses the original app ID; a different signing key may prevent updating an existing installation. Do not uninstall an existing copy without backing up saves/game data.

1. Enable the Thor's lower display in device settings. Disconnect other external displays.
2. Open the launcher and press **Preview bottom screen (no game needed)**.
3. Verify the bottom panel appears, taps change the status, tabs switch, and the primary display remains usable.
4. Enable **Experimental dual-screen mode**, then Play with your own game data. Test controller movement, camera, touch, suspend/resume and lower-screen off/on.
5. If nothing appears, collect `adb shell dumpsys display` and `adb logcat -d -s BG3DualScreen`. The app only uses a unique active Android presentation display; firmware exposing the lower display differently needs a separate adapter.

## Locally import icons (desktop prototype)

Install Pillow (Python 3.10+): `python -m pip install Pillow`. Unpack relevant game PAKs locally using a compatible LSLib tool from https://github.com/Norbyte/lslib (not bundled). Locate texture files and atlas metadata. DDS support depends on Pillow and the compression format; convert unsupported files locally to PNG first.

Create a JSON mapping. Example only; paths and crop coordinates below are placeholders, not verified BG3 asset metadata:

```json
{
  "fire_bolt": {"file": "example/atlas.dds", "crop": [0, 0, 64, 64]},
  "shield": {"file": "example/shield.png"}
}
```

Crop uses pixel coordinates [left, top, right, bottom], origin top-left. Supported preview IDs: attack, fire_bolt, ray_of_frost, magic_missile, shield, healing_word, dash, disengage, hide, jump, help, end_turn.

```sh
python tools/dualscreen/import_icons.py /path/to/unpacked mapping.json local-dualscreen/icons
adb shell mkdir -p /sdcard/Android/data/ch.plum.bg3/files/dualscreen/icons
adb push local-dualscreen/icons/. /sdcard/Android/data/ch.plum.bg3/files/dualscreen/icons/
```

Reopen the preview after copying. The app reads small PNGs by ID; missing icons use text labels. Never commit extracted assets or game data. The importer does not yet discover PAKs, atlas metadata, or icon IDs automatically. Next: derive real icon mappings from extracted game metadata, verify controller focus on Thor, then investigate a live game-state bridge.

## Validation status

Source review only; no APK build or Thor hardware test performed yet.
