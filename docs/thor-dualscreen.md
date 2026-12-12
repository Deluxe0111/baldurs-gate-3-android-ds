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

Reopen the preview after copying. The app reads small PNGs by ID; missing icons use text labels. Never commit extracted assets or game data. The manual importer remains available for overrides. See the automatic pipeline below.

## Validation status

Source review only; no APK build or Thor hardware test performed yet.

## Automatic desktop asset pipeline

Install Python 3.10+ and Pillow (`python -m pip install Pillow`) and download a compatible LSLib release with Divine from https://github.com/Norbyte/lslib/releases. On Windows use Divine.exe. The game install may be Windows or Linux for asset extraction; the Android runtime still requires its supported Linux executable.

Run from the repository root (PowerShell example):

```powershell
python tools/dualscreen/build_catalogue.py --game "D:\SteamLibrary\steamapps\common\Baldurs Gate 3" --divine "C:\Tools\LSLib\Divine.exe"
```

This uses Divine's regex-filtered extraction of local PAKs, reads spell definitions and English localisation, follows inherited fields, and resolves the technical Icon IDs to individual controller or tooltip images, or LSX atlas UVs. It emits `local-dualscreen/generated/catalogue.json` and `icons/`, including preview aliases. Missing icon or translation references remain null; unresolved aliases are reported. End Turn deliberately remains text. Source game data is read-only; temporary extraction is cleaned up. No game assets are bundled or uploaded.

For a previously unpacked merged tree with XML localisation, omit Divine:

```sh
python tools/dualscreen/build_catalogue.py --unpacked /path/to/extracted
```

Copy only the small preview alias images and catalogue as needed; for this prototype copying the entire icons folder also works:

```sh
adb shell mkdir -p /sdcard/Android/data/ch.plum.bg3/files/dualscreen/icons
adb push local-dualscreen/generated/icons/. /sdcard/Android/data/ch.plum.bg3/files/dualscreen/icons/
adb push local-dualscreen/generated/catalogue.json /sdcard/Android/data/ch.plum.bg3/files/dualscreen/catalogue.json
```

The current Android preview reads alias PNGs; the full catalogue is for the future live bridge and is not yet loaded by Android. Reopen the preview to see imported art. Use a fresh output directory for regeneration. Patch ordering is a filename-based approximation, not the game's full resource/mod priority system. Only English localisation and spell/action definitions are supported; some PAK versions, DDS compression modes, unusual atlas layouts and action IDs may need adjustments. Inspect the catalogue warnings and missing_preview_aliases before testing.

Synthetic regression tests (no BG3 data required):

```sh
python -m unittest discover -s tools/dualscreen -p "test_*.py"
```

References: [LSLib CLI](https://github.com/Norbyte/lslib/blob/master/Divine/CLI/CommandLineArguments.cs), [Larian icon documentation](https://docs.baldursgate3.game/Adding_Skill_and_Item_Icons), [BG3 icon atlas format](https://bg3.wiki/wiki/Modding:Creating_Item_Icons). Real PAK extraction and Thor validation are outstanding.
