# FL Studio on Ubuntu and Linux — the complete setup

Updated 24 December 2026. A practical guide to running the Windows edition of FL Studio on Linux with a dedicated Proton environment and FL Studio Plugin Tools.

## What this setup does

FL Studio Plugin Tools keeps FL Studio, its installers and the Plugin Manager on the same compatibility runtime, Windows filesystem and plugin database. A stable, private copy of Proton makes the environment reproducible even when Steam updates its compatibility tools. Recovery snapshots protect the installation when adding or updating software. Your music projects, samples and licenses remain yours.

- Tested on Ubuntu 24.04.5 LTS, x86-64, GNOME/Wayland with Wine's X11 driver through XWayland, FL Studio 2025 25.2.5.5319 and Proton 11.0-3 (`proton-11.0-3-x86_64`). The existing installation was validated; the fresh installation directions below use Image-Line's official Windows installer and have not yet been exhaustively tested from a clean machine.
- Dig 1.0.3 and Tessel were both tested for repeated sample drag-and-drop and normal mouse operation afterward. The fix is at the shared compatibility-runtime level.
- Image-Line officially supports the desktop edition on Windows and macOS. Linux, Wine and Proton are community compatibility workflows. Test the specific FL Studio version, plugins, audio interface and activation methods you use before relying on them for paid work.
- The toolkit contains source code only. Download FL Studio from Image-Line, Steam/Proton from Valve, and plugins from their respective publishers. Have valid licenses where required.

Useful starting points: [FL Studio installer](https://www.image-line.com/fl-studio/download/), [FL Studio requirements](https://support.image-line.com/action/knowledgebase?ans=82), [Valve Proton](https://github.com/ValveSoftware/Proton), and [FL Studio Plugin Tools source](https://github.com/Zacxxx/fl-studio-plugin-tools).

## 1. Prepare Linux

Use a 64-bit x86 desktop with working graphics drivers, a functional sound server and sufficient free SSD space. Ubuntu 24.04 LTS is the reference environment. The workflow is also applicable to current desktop distributions that can run Steam's x86-64 Proton build; package names, Steam library locations and graphics/audio integration may differ. ARM and non-desktop environments are outside the tested scope.

The utility needs Python 3.11 or later and rsync. Git is useful for source updates. Zenity enables the graphical menu; xdg-utils opens help and backup folders. Steam should be installed and able to launch Proton-based Windows applications normally. Keep your distribution's graphics drivers and 32-bit Steam support current through its normal package-management process.

Ubuntu or Debian (install Steam from your distribution or [Valve](https://store.steampowered.com/about/) separately if needed):

```bash
sudo apt update
sudo apt install python3 rsync git zenity xdg-utils
python3 --version
```

If Steam is not installed on Ubuntu, enable the Multiverse repository in Software & Updates if required, refresh APT and install the native package when available. Alternatively download the official Steam `.deb` and install it with APT from its download location. Install either route, launch Steam, sign in and let its client update. Keep Steam's normal library layout for the steps below.

```bash
sudo apt update
sudo apt install steam-installer
```

Optional Ubuntu audio and MIDI inspection tools:

```bash
sudo apt install pavucontrol alsa-utils
```

Fedora:

```bash
sudo dnf install python3 rsync git zenity xdg-utils
```

Arch Linux:

```bash
sudo pacman -Syu python rsync git zenity xdg-utils
```

On Debian derivatives, Fedora, Arch and other distributions, use the appropriate Steam package and follow your distribution's instructions for graphics drivers and multiarch. A native Steam installation is the reference; Flatpak may require additional filesystem permissions or a sandbox-specific workflow and has not been validated with these exact commands.

Check available disk space before installing. The Windows application, plugins, large sample libraries, Proton and recovery snapshots may collectively use tens of gigabytes. A local filesystem with normal Unix symlink and permission support is preferred for the prefix and backups.

```bash
df -h "$HOME"
```

## 2. Obtain and pin Proton

Open Steam, install the Proton 11.0 compatibility tool from Steam's Library/Tools or through a Windows game's Compatibility selection, and wait for the download to finish. Steam can store Proton in its default installation or a different Steam library. Open the installed tool's local files to identify its directory. For a common native Steam setup, the path is `$HOME/.local/share/Steam/steamapps/common/Proton 11.0`; older installations can use `$HOME/.steam/debian-installation` or `$HOME/.steam/steam`.

Clone the toolkit and inspect the specific build you have. The October build identified as `proton-11.0-2e-x86_64` exhibited a stale mouse-capture bug in external VST dragging. The later November build `proton-11.0-3-x86_64` fixed it on the reference machine. A folder named Proton 11.0 alone does not establish which build is installed.

```bash
mkdir -p "$HOME/src"
git clone https://github.com/Zacxxx/fl-studio-plugin-tools.git \
    "$HOME/src/fl-studio-plugin-tools"
cd "$HOME/src/fl-studio-plugin-tools"
steam_root="$HOME/.local/share/Steam"
proton_source="$steam_root/steamapps/common/Proton 11.0"
cat "$proton_source/version"
```

Adjust `steam_root` and `proton_source` to your actual paths. The tested version file contains `1795447021 proton-11.0-3-x86_64`. Steam may serve a newer build over time, so inspect it before copying. Use a known-good private copy, or validate a newer build with the test checklist later in this guide. The toolkit does not mirror or distribute Proton binaries.

```bash
runtime="$HOME/.local/share/fl-studio-tools/runtime/Proton-11.0-3"
python3 scripts/pin_proton.py "$proton_source" "$runtime"
```

For a different version use a different destination name. The script copies the runtime into a dedicated folder without replacing an existing different runtime. It prints a JSON fragment with the selected path and fingerprints. Keep the output for configuration. A runtime that lives inside Steam's automatically updated tool directory can change without warning; use the private copy for all launches.

## 3. Install FL Studio into its own prefix

Obtain the Windows x64 installer from [Image-Line's official download page](https://www.image-line.com/fl-studio/download/). Keep the installer in Downloads. The dedicated `STEAM_COMPAT_DATA_PATH` is a directory that Proton will populate with a `pfx` subdirectory; it is separate from individual Steam games or a system Wine prefix.

For a new installation, use the same `runtime` and `steam_root` variables from step 2. Replace the filename with your downloaded installer. Run the full block in the same terminal. This uses the Proton runtime directly, outside of a Steam game, with the dedicated compatibility directory.

```bash
prefix="$HOME/.local/share/fl-studio-proton"
mkdir -p "$prefix"
installer="$HOME/Downloads/flstudio_win64.exe"
STEAM_COMPAT_DATA_PATH="$prefix" \
STEAM_COMPAT_CLIENT_INSTALL_PATH="$steam_root" \
SteamAppId=0 SteamGameId=0 \
"$runtime/proton" run "$installer"
```

Allow the installer to finish and use the standard Windows installation location. Install the DAW's included prerequisites normally. If the installer asks to restart, close the installer and let the Proton process exit before starting FL Studio. Do not mix `wine`, another Proton version or a default Wine prefix into this process. This installation uses your own Windows installer and license.

Locate the actual FL Studio and Plugin Manager executables. FL Studio's installation folder varies by version.

```bash
find "$prefix/pfx/drive_c/Program Files/Image-Line" \
    -type f \( -iname FL64.exe -o -iname PluginManager.exe \) -print
```

Run FL Studio once using its discovered executable and the same environment. For FL Studio 2025 the example is:

```bash
app="$prefix/pfx/drive_c/Program Files/Image-Line/FL Studio 2025"
STEAM_COMPAT_DATA_PATH="$prefix" \
STEAM_COMPAT_CLIENT_INSTALL_PATH="$steam_root" \
SteamAppId=0 SteamGameId=0 \
"$runtime/proton" run "$app/FL64.exe"
```

Complete licensing through the official Image-Line account and supported unlock workflow. Start with the trial if you are evaluating compatibility. Verify that FL Studio opens its normal interface, then close it completely. Account login and offline activation compatibility can depend on the specific version and network/authentication component.

## 4. Set up the shared plugin database and loader

FL Studio maintains a plugin database containing its scan records and presets. In a default Windows installation the database in the Windows user's Documents is also the Plugin Manager's database. If you have moved FL Studio's user-data folder or use a separate existing app installation, identify both locations and make sure they resolve to the same physical directory. The toolkit checks this rather than silently replacing either copy.

In FL Studio choose Options > File settings and inspect the User data folder. The plugin database is generally beneath `FL Studio/Presets/Plugin database`. In the standard prefix the Windows profile is `steamuser`.

```bash
find "$prefix/pfx/drive_c/users" -type d -name 'Plugin database' -print
config_dir="${XDG_CONFIG_HOME:-$HOME/.config}/fl-studio-tools"
mkdir -p "$config_dir"
cp -n config/settings.example.json "$config_dir/settings.json"
```

Open `settings.json` in a text editor. Set `prefix` to the directory containing `pfx`, `app` to the actual FL Studio application folder, `launcher` to its Windows executable and `manager` to the real Plugin Manager executable. Set `runtime` to your private Proton copy and `steam` to your native Steam root. Set `database` and `profile_database` to the actual shared plugin database. Set `backups` to a separate directory outside the installation and Proton runtime. For a different existing app layout set all paths explicitly; do not copy someone else's Windows app or registration files.

The example config targets the verified 2025/Proton 11.0-3 combination. If you pinned a different build, replace the `runtime` and entire `runtime_hashes` object with the JSON values emitted by the pin script. The default hashes are for the reference x86-64 build. The `doctor` check enforces the configured fingerprints.

```bash
python3 src/fl_studio_tools.py doctor
python3 src/fl_studio_tools.py inventory
python3 src/fl_studio_tools.py launch
```

If `doctor` reports a database mismatch, stop and inspect both directories before changing anything. With FL Studio closed, back them up, decide which database is authoritative, and merge needed presets or scan them again. If one profile location must point at a separate canonical database, move the old directory to a dated backup before creating a symbolic link. Never overwrite or remove a nonempty plugin database blindly.

You can create your own Linux shell shortcut without using a different Wine prefix. This example installs a user-local command that runs the toolkit from the clone above.

```bash
mkdir -p "$HOME/.local/bin"
cat > "$HOME/.local/bin/fl-studio-tools" <<'SH'
#!/bin/sh
exec python3 "$HOME/src/fl-studio-plugin-tools/src/fl_studio_tools.py" "$@"
SH
chmod +x "$HOME/.local/bin/fl-studio-tools"
```

If `~/.local/bin` is not on your PATH, use its full path or add it using your shell's normal configuration. From now on, use `fl-studio-tools launch`, `fl-studio-tools menu` or the explicit Python commands in this guide. For a graphical desktop app entry, create the following user-local launcher after installing the shell shortcut. Its Exec line embeds the absolute command when the file is written.

```bash
applications="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
mkdir -p "$applications"
cat > "$applications/fl-studio-proton.desktop" <<EOF_DESKTOP
[Desktop Entry]
Type=Application
Name=FL Studio (Proton)
Exec="$HOME/.local/bin/fl-studio-tools" launch
Terminal=false
Categories=AudioVideo;Audio;
EOF_DESKTOP
```

Search your desktop's application menu for FL Studio (Proton). For the plugin tools menu, use `fl-studio-tools menu` from a terminal or create an additional desktop entry using `menu` as the argument.

## 5. Set up audio and MIDI

Before opening FL Studio, confirm your Linux desktop can play audio through the intended output and record through the intended input. On a PipeWire/WirePlumber desktop `wpctl status` reports audio devices and streams. On PulseAudio-compatible systems a sound settings panel or `pavucontrol` can help inspect application routing. The Windows host sees the emulated audio devices provided by Proton/Wine; a native Linux audio interface does not automatically make its Windows ASIO driver compatible.

```bash
wpctl status
```

Open FL Studio through the shared launcher. In Options > Audio settings, choose an available audio device, for example FL Studio ASIO if it works in your configuration or a compatible Windows audio device exposed by Wine. Start at 44.1 or 48 kHz and a moderate buffer such as 512 samples. Test a stock instrument and check that the Master meter moves and your intended output receives sound. Lower the buffer step by step only if playback stays clean. If you hear pops, underruns or stutter, increase the buffer and check CPU load, device selection and the Linux output routing. The actual optimal buffer depends on your machine, plugins and interface.

For input, select the appropriate input device in the chosen driver, assign a Mixer track, check channel mapping and test monitoring at a safe level before recording. Use the interface's native direct monitoring if available. A device-specific Windows ASIO driver or WineASIO may require further setup; those paths are outside the tested baseline. Refer to [FL Studio audio settings](https://www.image-line.com/fl-studio-learning/fl-studio-online-manual/html/envsettings_audio.htm) for driver and buffer controls.

Connect MIDI devices before starting FL Studio. Under Options > MIDI settings, select the detected input, enable it, and choose a suitable controller type (generic controller is a starting point for devices without a script). Check the input indicator and play a stock instrument. For MIDI problems, verify the Linux device is present first (`lsusb` and, with ALSA utilities installed, `aconnect -l`), then check the Windows MIDI routing inside FL Studio. Use a hardware-specific mapping only when verified.

## 6. Install and scan Windows plugins

The Windows FL Studio process needs Windows-format plugins. Choose a publisher's 64-bit Windows VST3 release for new purchases when available. Preserve existing VST2 plugins and their identifiers for projects using them. Linux `.so` or native Linux VST3 binaries cannot be loaded directly into this Windows host; a native Linux DAW and a separate bridge are different workflows.

Download your plugin from its manufacturer, unpack ZIP archives into a temporary directory, and read its installer instructions. Close FL Studio and Plugin Manager before installing. Run the manufacturer's installer through the toolkit, which takes a recovery snapshot first and uses the same prefix and runtime as FL Studio.

```bash
fl-studio-tools install "$HOME/Downloads/Plugin Setup.exe"
```

MSI files are also supported. Use the vendor's installer when runtimes, audio models, additional content, services or registration are required. The standard Windows VST3 directory is `C:\Program Files\Common Files\VST3`, located under the dedicated prefix on disk. Keep vendor content in its expected location. Do not copy arbitrary DLLs into FL Studio itself or replace a registered plugin file manually.

For a plugin distributed as an extracted Windows 64-bit VST3 file/bundle or VST2 DLL, use the import command. The importer refuses unsupported binaries, symlinks and existing destinations. It also copies a matching adjacent `.instruments` folder when present. Installer-specific dependencies still need their official installation process.

```bash
fl-studio-tools import "$HOME/Downloads/Example.vst3"
```

After an installation or import, run the scan command. This launches FL Studio's own Plugin Manager from the same prefix, with a prior recovery snapshot. Check the standard VST3 path and any additional vendor VST2 paths. Enable Verify plugins, then use Find installed plugins (the label may differ by version). For updates use the option to rescan previously verified plugins when necessary.

```bash
fl-studio-tools scan
fl-studio-tools inventory
```

Close the manager, launch FL Studio and open the new instrument from the generators list or the effect from a mixer slot. Test the interface, sound, activation, saved state and project reopening. A successful scan only establishes discovery. Follow [Image-Line's plugin installation instructions](https://www.image-line.com/fl-studio-learning/fl-studio-online-manual/html/basics_externalplugins.htm) and [File settings and Plugin Manager documentation](https://www.image-line.com/fl-studio-learning/fl-studio-online-manual/html/envsettings_files.htm).

## 7. Organize projects and samples

Sample packs are audio assets and generally do not need a Windows plugin installer. Keep them in a dedicated Linux folder, for example `~/Music/Music Making/Sample Packs`, and extract each purchased archive into its own named folder while preserving its internal categories. Leave original WAV/AIFF files unmodified and keep the original download or another backup when practical.

Create separate folders for projects, exports and sample packs. Back them up independently from the Wine prefix. In FL Studio choose Options > File settings and add the sample-library folder to the Browser extra search folders. To select a Linux folder from a Windows file dialog in Wine, the Z: drive usually exposes the Linux filesystem; browse to `Z:\home\YOUR_USER\Music\Music Making\Sample Packs` (the mapping can vary). The browser can then locate samples without copying your entire library into the prefix.

Some plugins write audio chops, takes or generated files to their own Documents folder under the Windows profile. Consult the plugin's settings to locate those exports and add them to the FL browser if useful. Keep project-linked files in stable locations. When moving a project to another machine, include its dependent audio and use a project data folder or FL Studio's zipped project export where appropriate.

## 8. Fix external VST drag-and-drop

In the original Proton 11.0-2e setup, the first drag from an external VST could successfully export or drop a sample, then FL Studio's left click or next drag would remain locked. It occurred in both Dig and Tessel; FL Studio's native Edison did not show the same behavior on this machine. Disabling interface animations did not solve it. A Win32 diagnostic saw the physical left button released while Wine's `WineDragDropTracker32` still held mouse capture, sometimes alongside the host's own panel capture.

The successful fix was a runtime upgrade, from `proton-11.0-2e-x86_64` to `proton-11.0-3-x86_64`. We first tested the newer build against an isolated copy of the FL Studio application and prefix. Then we made a full recovery snapshot of the real installation, pinned the new runtime and relaunched the original app. Repeated drags in both plugins worked, and the same diagnostic reported no captured mouse window after the drop. The exact upstream commit responsible has not been established. The toolkit uses the runtime that passed the test; no per-plugin patch or automatic drag-cancellation code is required.

Verify the behavior with a local sample you own: perform three different exports to the Playlist, click an unrelated control, drag a further item, and save and reopen a disposable test project. Test multiple third-party VSTs if they support file export. A fix verified with two plugins should not be read as a guarantee for every plugin or display environment.

## 9. Back up, upgrade and recover safely

Keep stable working versions of your DAW, prefix and plugins. The toolkit's `backup` action takes a full recovery snapshot of the prefix and the application when it lives separately. Subsequent snapshots reuse unchanged files between snapshots, while preserving independent live files. They are local recovery copies, not off-device backups. Projects, sample libraries and database targets outside these folders need separate backups. Keep enough free space and do not edit the recovery copies directly.

```bash
fl-studio-tools backup
```

When upgrading an existing older Proton build, first save and close all FL Studio and plugin installer windows and back up. Keep the old runtime folder. Pin a new Steam runtime copy under a distinct destination using step 2, test it on a separate app/prefix copy, and update the real `settings.json` runtime and fingerprint values only after the test. Ensure any database symlinks in a test prefix refer to the copied database rather than the live one. Test the normal launcher with a disposable project after switching, including audio, MIDI, VST scanning, playback and export.

For ordinary plugin or FL Studio updates, use the trusted vendor installer with the same dedicated prefix and pinned Proton build. Back up first and verify new and old projects. If changing multiple components, change one at a time to isolate regressions.

If recovery is required, close FL Studio and choose a complete snapshot directory name from the backups folder. Restore stages a copy before switching directories and retains the prior live trees with `.before-restore-...` names. To roll back a runtime upgrade as well, use the runtime path and fingerprints from that snapshot's saved `settings.json` (after verifying the old runtime still exists); the restore command restores the installation trees, not the current config file automatically. Do not point a downgraded runtime at a prefix modified by a newer build until the matching backup has been restored.

```bash
fl-studio-tools restore SNAPSHOT_DIRECTORY_NAME
fl-studio-tools doctor
```

Protect backups because they may contain plugin registrations and private files. Keep an independent external-drive or cloud backup of original work and valuable sample content.

## 10. Troubleshooting and verification

If FL Studio will not open, run `doctor`, verify the configured launcher path and runtime fingerprints, and inspect the most recent log under `${XDG_STATE_HOME:-$HOME/.local/state}/fl-studio-tools/logs`. Confirm that all FL Studio-related Windows processes have closed before retrying. Avoid launching with a different Wine binary or deleting a prefix to resolve a single failure.

If a VST is missing, verify that it is the Windows x64 build installed inside the dedicated prefix, inspect `inventory`, check the standard plugin paths and rescan using Verify plugins. If discovery works but opening fails, check vendor prerequisites, activation, and its own Wine compatibility. If a previously saved project no longer identifies a plugin, check its format, version and plugin ID before replacing it.

If audio is missing or crackles, check the Linux output and stream, FL Studio's selected audio driver, buffer, sample rate and the Mixer Master routing. For MIDI, confirm Linux detection and the FL Studio input assignment. If external drag-and-drop leaves a stuck cursor, verify the exact pinned runtime and distinguish a successful sample export from a successful drop. The FL Browser can access exported files as a temporary fallback.

Before using a machine for real work, run this acceptance checklist:

- Launch the DAW from the configured loader and check `doctor` succeeds with the intended runtime.
- Play a stock instrument, check the intended audio output, and test recording and MIDI if used.
- Scan one trusted instrument and one effect and confirm that both load and retain their state after reopening a project.
- Drag several local samples or exports into the Playlist from an external VST and check that the next drag and mouse clicks still work.
- Save a disposable project with samples and plugins, close FL Studio, and reopen it through the same loader.
- Create a recovery snapshot and maintain independent project and sample-library backups.

Useful references: [Valve Proton repository](https://github.com/ValveSoftware/Proton), [FL Studio official download](https://www.image-line.com/fl-studio/download/), [Image-Line audio settings](https://www.image-line.com/fl-studio-learning/fl-studio-online-manual/html/envsettings_audio.htm), [Image-Line plugin installation](https://www.image-line.com/fl-studio-learning/fl-studio-online-manual/html/basics_externalplugins.htm), and [Image-Line file settings and browser](https://www.image-line.com/fl-studio-learning/fl-studio-online-manual/html/envsettings_files.htm). Report your Linux distribution, desktop session, FL Studio version, exact Proton build, driver and plugin version when sharing a compatibility report. Remove personal directories, license data and private identifiers from any log shared publicly.
