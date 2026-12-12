# Thor dual-screen prototype (experimental)

This branch adds a standalone Android Presentation companion. It is not a second game renderer. Main gameplay, input JNI and Vulkan are unchanged. The launcher mock preview uses MOCK data; game mode uses the read-only state bridge described below. Tapping actions never sends gameplay commands. Existing HUD remains visible.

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

## Read-only game state bridge (experimental)

The game-mode companion now displays a live-provider view, not the mock hotbar.
The launcher retains **Preview bottom screen** (mock UI) and adds **Preview state bridge** (protocol test without a game).
The viewer loads the existing local catalogue and matches spell IDs to names, descriptions and extracted icons. Tap to inspect; no casting or inventory changes occur.

### Test without BG3

Open Preview state bridge, then from the repository root with ADB connected:

```sh
python tools/dualscreen/send_fixture.py
```

Health should change each second; Spells, Resources and Inventory should show clearly marked synthetic data. Stop the sender and verify the view clears after about 3.5 seconds. If the app uses a different data root, use --directory with the bridge directory logged by BG3DualScreen. The fixture deliberately does not simulate real game integration.

### Protocol and exporter

The files are under the game user directory's `Larian Studios/Baldur's Gate 3/Script Extender/ThorCompanion/`.
Android writes request.json with schema_version 1 and a random session UUID. A provider reads it and writes state.json with schema_version, session, monotonically increasing sequence, source (fixture or bg3se-host), character {id,name,hp,max_hp}, spells [{id}], resources [{id,name,level,amount,max}], inventory [{id,name}]. It must update at least once every 3 seconds. Android rejects mismatched sessions, repeated/older sequences, invalid JSON and oversized payloads. Stale state is cleared. This is local-only; no listener sockets and no command execution.

`tools/dualscreen/exporter/BootstrapServer.lua` is a standalone server-side exporter for a compatible Script Extender; it reads the host character's spellbook, health, resource entries and primary inventory. It is not a packaged or installed mod yet. To investigate on desktop Linux with a working BG3LE installation, load it from a development server Lua mod/console and create request.json under the extender's actual Script Extender directory. Its schema is based on [BG3SE API](https://github.com/Norbyte/bg3se/blob/main/Docs/API.md) and [component IDE helpers](https://github.com/Norbyte/bg3se/blob/main/BG3Extender/IdeHelpers/ExtIdeHelpers.lua). It needs testing against the installed extender/game versions. The host character is not necessarily the currently selected character; spellbook entries are not the actual hotbar, and resource/inventory extraction is best effort.

### Critical runtime blocker

[BG3LE](https://github.com/lenonk/bg3le) is built for native x86-64 Linux, uses Linux preload and hooks game functions. This runtime instead explicitly loads guest ELF images (bg3, libOsiris, libBink) in runtime/src/elf_loader.c, and its libc shim supports a fixed set of dlopen targets. Simply adding LD_PRELOAD or copying a BG3LE shared library will not load the extender into the translated guest. An Android-aware guest loader/hook adapter or another verified engine state provider is required. Do not preload an x86-64 .so into the ARM64 Android process. The next milestone is to prove the exporter on native Linux, then choose a translated guest extension strategy and validate it on Thor. No actual Android state producer or gameplay command path is implemented yet.

## Guest runtime integration diagnostic

The build now generates a project-authored x86-64 ELF from `tools/dualscreen/guest_probe.S` and packages it as an APK asset. It has no dependencies, TLS or constructors. The build validates its dynamic imports and relocations with readelf. It is never loaded through Android's native dlopen.

Enable **Developer: run guest ELF probe (slow cold startup)** in the launcher, then start BG3 with valid game data. The runtime maps the extra image before relocations, registers a dedicated SysV host trampoline, resolves the guest export and invokes it once on the engine thread before game constructors. The guest calls the host with six integer arguments, reads a relocated local pointer and returns the expected 0x1249. A failed probe stops startup; disable the checkbox and restart the game process to return to normal. Keep this diagnostic off for normal gameplay: it intentionally bypasses the existing AOT/disk JIT cache to avoid probe-address cache contamination.

```sh
adb logcat -d -s BG3ELF BG3DualScreen
```

Expected marker: THOR_PROBE PASS. If missing or FAIL, capture surrounding BG3ELF/JIT/crash logs. A passing result demonstrates only this limited additional-image ABI, not arbitrary shared library loading, native hooks, or real BG3 state extraction. APK build and ARM64 translated execution have not been verified. The existing game renderer and normal startup remain unchanged when the probe is disabled.

Remaining integration gaps: recursive DT_NEEDED and symbol versions, TLS per module, relocations beyond the current limited set, safe guest hook registration with translated-code invalidation, and BG3LE's engine/OS dependencies. Do not enable arbitrary LD_PRELOAD or memory patching. Next step after the probe passes is a narrow engine-thread observation hook, selected using verified symbols or version-specific signatures from the user's own game.

## CI test APK and hardware test order

The [Thor test APK workflow](https://github.com/Deluxe0111/baldurs-gate-3-android-ds/actions) runs synthetic catalogue tests, a native x86-64 probe reference harness, the standard Docker lazy-JIT build and APK-content checks on pushes to thor-dualscreen. Download the thor-test-apk artifact from a successful run, unzip and verify SHA256SUMS.txt. No game files are used in CI. The APK uses the original application ID and an ephemeral debug signing key: it will not update an installation with a different signer. Back up saves and game data first; never uninstall solely to fix a signature mismatch. For repeat installations with existing data use a local build signed with the same key as your previous build.

Test in this order:
1. Install on Thor, open launcher and run Preview bottom screen (no game required).
2. Verify touch on all tabs, turn the lower screen off/on, and collect display diagnostics if absent.
3. Run Preview state bridge and send the ADB fixture. Check changing HP, spell names, resources, inventory and stale-state clearing.
4. With your valid Linux game data, launch normally with both experimental options OFF; establish a baseline.
5. Enable dual-screen mode, launch again, verify physical controls and companion coexist. Waiting for game-state exporter is expected.
6. Enable the guest ELF probe on a separate startup; collect THOR_PROBE PASS/FAIL and nearby logs. Disable after testing.
7. Run the local asset catalogue tool on your PC and import icons; verify actual art in the previews.

Capture diagnostics:
```sh
adb shell dumpsys display > thor-displays.txt
adb logcat -d -s BG3ELF BG3DualScreen > thor-probe.txt
```

Native reference success does not imply translated ARM64 success. Hardware and real engine integration remain outstanding.
