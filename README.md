# FL Studio Plugin Tools

An early Linux utility for an existing Windows FL Studio installation under Proton. It can run plugin installers in the same prefix, import extracted 64-bit Windows VST2/VST3 files, open FL Studio’s Plugin Manager, and inventory plugin files and scan records.

## Start here

Read the [complete FL Studio on Ubuntu and Linux guide](docs/fl-studio-linux.md) for a fresh installation, audio/MIDI, VSTs, sample libraries, updates and troubleshooting. A tested Proton upgrade from 11.0-2e to 11.0-3 resolves the external VST drag-and-drop mouse lock in Dig and Tessel on the reference setup. See the [release notes](CHANGELOG.md) and [website edition of the guide](https://www.zachari.xyz/blog/fl-studio-linux/).

## Set up the alpha

You need Python 3.11+, rsync, a dedicated initialized Proton prefix, and your own FL Studio installation. Install Zenity for the optional graphical menu. This repository distributes the utility source. Install FL Studio, your plugins, and Proton separately.

1. Copy the example configuration and edit it to match your installation. Locate the real Plugin Manager executable in your version of FL Studio.
   ```sh
   config_dir="${XDG_CONFIG_HOME:-$HOME/.config}/fl-studio-tools"
   mkdir -p "$config_dir"
   cp -n config/settings.example.json "$config_dir/settings.json"
   ```
2. Set `prefix` to the directory containing `pfx`. Set `launcher` and `manager` to the actual Windows executables. Set `database` and `profile_database` to the directories used by FL Studio and Plugin Manager. They must already resolve to the same directory.
3. Check your paths and inspect the inventory before modifying anything.
   ```sh
   python3 src/fl_studio_tools.py doctor
   python3 src/fl_studio_tools.py inventory
   ```

Set `FL_STUDIO_TOOLS_CONFIG` to use a different settings file. The example configuration pins the verified Steam Proton 11.0-3 x86-64 build. Copy your installed Proton build to a private location with `python3 scripts/pin_proton.py SOURCE DESTINATION` and put its emitted `runtime` and `runtime_hashes` settings in your config. This keeps Steam updates separate from the DAW. If using a different build, test it before adopting it.

## Commands

| Command | What it does |
| --- | --- |
| `menu` | Opens the Zenity menu |
| `launch [project.flp]` | Runs the configured FL Studio executable |
| `install /path/to/installer.exe` | Creates a backup, then runs your Windows EXE or MSI installer |
| `import /path/to/plugin.vst3` | Creates a backup, then imports the extracted Windows plugin. VST2 DLL files are also supported |
| `scan` | Creates a backup and opens FL Studio’s own Plugin Manager. Enable **Verify plugins**, then choose **Find installed plugins** |
| `backup` | Snapshots the prefix and any separate FL Studio app directory |
| `restore SNAPSHOT_DIRECTORY_NAME` | Restores a complete snapshot and retains the previous installation trees |
| `inventory` | Lists files and discovery records |
| `doctor` | Checks install paths, the common database, and optional runtime hashes |

Pass commands to `python3 src/fl_studio_tools.py`. Use a trusted installer and close FL Studio before modifying the installation. Recovery preserves symlinks. Back up separate projects, sample libraries, and database targets independently when they live outside the configured directories. Installer logs live in `${XDG_STATE_HOME:-$HOME/.local/state}/fl-studio-tools/logs`. A successful scan indicates discovery. Open the plugin inside FL Studio to verify playback.

This alpha has automated checks for configuration, process locking, snapshots, restore, and installer checks. Vendor-specific installers, FL Studio builds, and plugin playback need their own compatibility checks.

Run the suite with `./scripts/test.sh`.
