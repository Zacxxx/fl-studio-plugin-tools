# Changelog

## 0.1.0-alpha.2 — 24 December 2026

- Pin the reference configuration to the tested Steam Proton 11.0-3 x86-64 build and fingerprint the version, launcher, Wine server, OLE library and X11 driver.
- Add a private runtime-copy helper that preserves the source and refuses to replace a different pinned version.
- Add a complete [FL Studio on Ubuntu and Linux guide](docs/fl-studio-linux.md), including the external VST drag-and-drop investigation and safe runtime upgrade process.

### Compatibility verification

On Ubuntu 24.04.5 LTS, GNOME/Wayland with XWayland and FL Studio 2025 25.2.5.5319, Proton 11.0-2e retained mouse capture after a sample drag from external plugins. The next click or drag could lock up. An isolated trial of Proton 11.0-3 succeeded, and the same build was then pinned in the regular loader after a recovery snapshot. Repeated dragging in Dig 1.0.3 and Tessel was verified by the user; a Win32 diagnostic confirmed no captured mouse window remained after the drop.

This is a runtime update, not a per-plugin patch. The specific upstream code change is unconfirmed. Fresh installation and other distributions/plugins require their own verification.

## 0.1.0-alpha.1

Initial source release of the shared Proton plugin-management, scanning and recovery utility.
