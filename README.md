# KeySwitcher

<p align="center">
  <b>A lightweight native switcher and live quota monitor for OpenAI Codex and Google Antigravity (CLI & IDE). macOS menu bar and Windows system tray.</b>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/platform-macOS%2013%2B%20%7C%20Windows%2010%2B-black?style=flat-square" alt="macOS 13+ / Windows 10+">
  <img src="https://img.shields.io/badge/Swift-5.9%20%7C%20SwiftUI-orange?style=flat-square&logo=swift" alt="SwiftUI">
  <img src="https://img.shields.io/badge/Python-3.9%2B%20(stdlib%20only)-blue?style=flat-square&logo=python" alt="Python 3">
  <img src="https://img.shields.io/badge/Dependencies-0%20external-brightgreen?style=flat-square" alt="Zero Dependencies">
  <img src="https://img.shields.io/badge/license-MIT-green?style=flat-square" alt="MIT License">
</p>

<p align="center">
  <img src="assets/preview.png" alt="KeySwitcher macOS Menu Bar Preview" width="580">
</p>

---

## Features

- **Single-Click Instant Switching**:
  - **OpenAI Codex**: Swaps token slots, safely persists current token state, performs a graceful restart, and automatically reopens your active conversation thread (`codex://threads/<id>`).
  - **Google Antigravity**: Simultaneously synchronizes authentication across both **CLI** (macOS Keychain) and **IDE** (SQLite storage) with a single action, refreshing stale CLI access tokens before switching without triggering repetitive Keychain authorization dialogs.

- **Live Menu Bar Quota Monitor & Visual Customizer**:
  - Real-time remaining percentage and color-coded status badges directly in the macOS menu bar using native SF Symbols.
  - **Codex**: 5-hour window (`clock`) and weekly window (`calendar`).
  - **Antigravity**: Independent breakdowns for **Gemini** (`sparkle`) and **Claude / GPT** (`bolt`) quotas.
  - **Interactive Drag-and-Drop Customizer**: Dedicated settings window to reorder, add, or remove menu bar slots with granular control over **OpenAI Codex**, **Antigravity CLI (Gemini)**, **Antigravity CLI (Claude / GPT)**, **Antigravity IDE (Gemini)**, and **Antigravity IDE (Claude / GPT)**.
  - Antigravity can be hidden from both the menu bar and the popover with **Show Antigravity** in the settings menu.

- **Unified Dual Dashboard with Dynamic Multi-Display Sizing**:
  - Compact side-by-side view showing both Codex and Antigravity accounts simultaneously without tab toggling.
  - **Dynamic Height Scaling**: Popover automatically adapts its height to the active display (5K, 1440p, or laptop screen), staying comfortably above the macOS Dock with safe margins.
  - **Content-Aware Geometry**: Stays tight and compact with few accounts, and seamlessly expands with unified vertical scrolling when managing many accounts.
  - **Ultra-Compact Cards & Fast Hover Tooltips**: Reset countdowns and timestamps (`5h: 85% • resets in 2h 50m (18:26)`) are moved into lightweight, frosted-glass tooltips that appear instantly on hover (120ms delay), saving vertical space and keeping cards ultra-clean.
  - Displays plan badges (`Plus`, `Pro`, `Ultra`) and color-coded usage progress bars.
  - **Even-pace tick**: a thin mark on each usage bar shows how much of the window has already elapsed. Fill past the tick means the limit is burning faster than an even pace; the tooltip adds the remaining percentage at even pace.
  - Shows each Codex account's banked rate-limit resets and lets you use one, always with a confirmation. The button is disabled only while the account's limits are completely unused.

- **Local & Privacy-Focused**:
  - Zero telemetry, zero external tracking servers.
  - Tokens are stored strictly in local macOS Keychain items and `chmod 600` files.
  - Tap-to-reveal email masking protects account privacy during screencasts.

- **Zero External Dependencies**:
  - Pure native Swift / SwiftUI / AppKit application.
  - Backend engine runs on standard macOS Python 3 (`/usr/bin/python3`) using only the standard library — no `pip`, `venv`, or `node_modules` required.

- **Drag-and-Drop Reordering**:
  - Reorder your accounts by dragging handle bars, with tactile visual feedback and persistent preference storage.

- **Isolated Authentication**:
  - Add new accounts or re-authorize expired sessions inside an isolated browser environment without interrupting your current workflow.

- **Bilingual Localization (English & Russian)**:
  - Automatic system locale detection with instant in-tray language switching (`System`, `English`, `Русский`).

---

## Quick Start

### Installation

Clone the repository and run the automated installer.

**macOS**

```bash
git clone https://github.com/uginy/keySwitcher.git
cd keySwitcher
./install.sh
```

The script compiles the native binary, bundles the engine into `KeySwitcher.app`, signs it with your local development identity, installs it to `/Applications`, and launches the menu bar item.

**Windows**

```powershell
git clone https://github.com/uginy/keySwitcher.git
cd keySwitcher
powershell -ExecutionPolicy Bypass -File .\install.ps1
```

The script copies the Python engine and tray app to `%LOCALAPPDATA%\KeySwitcher`, imports the current Codex session as slot 1 if needed, creates Start Menu / Startup shortcuts, and launches the tray icon. Requires Python 3.9+ on PATH. No `pip` packages.

### Updating

To pull the latest changes and rebuild:

```bash
git pull
./update.sh          # macOS
.\update.ps1         # Windows
```

### Uninstallation

To cleanly remove the application and runtime metadata:

```bash
./uninstall.sh       # macOS
.\uninstall.ps1      # Windows
```
*(Token slots in `~/.codex/accounts/` and Keychain / Credential Manager items are preserved by default).*

---

## Architecture

```
[ macOS Menu Bar | Windows tray ]
       │  (AppKit + SwiftUI  /  Python + Tk + NotifyIcon)
       ▼
 KeySwitcher
       │
       ├──► OpenAI Codex
       │       ├─► Slots:  ~/.codex/accounts/auth_*.json
       │       ├─► Active: ~/.codex/auth.json
       │       └─► API:    chatgpt.com/backend-api/wham/usage, wham/rate-limit-reset-credits/consume
       │
       └──► Google Antigravity
               ├─► CLI:    macOS Keychain / Windows Credential Manager (service=gemini)
               ├─► IDE:    state.vscdb (Application Support on macOS, %APPDATA% on Windows)
               └─► API:    cloudcode-pa.googleapis.com (loadCodeAssist, retrieveUserQuotaSummary)
```

### How Antigravity quota is read

- The engine calls `retrieveUserQuotaSummary` on the production and daily `cloudcode-pa` hosts and keeps the highest usage per window. The hosts sometimes disagree, and one may return an unused placeholder.
- Requests use the `antigravity/hub/<installed version>` user agent. The quota API returns the Gemini group only to that client (the Antigravity 2.38+ app); with any other user agent you get Claude / GPT only.
- Accounts added through KeySwitcher's own login request the same OAuth scopes as the official app, `aicode` included.

**Troubleshooting "no data"**

- *Gemini: no data* on every account: the installed Antigravity version or the API changed again. Compare with `python3 engine/antigravity.py status` and the app's *View Usage* panel.
- *No data* on one account only: Google may want that account verified ("Verify your account to continue"). Sign in to it in Antigravity, finish the check, then re-add the account in KeySwitcher with **+**.

---

## CLI Reference

The core engine can also be operated directly from the terminal or integrated into custom shell scripts:

### Codex Engine (`engine/keyswitcher.py`)

```bash
# Check status and quota of all Codex accounts
python3 engine/keyswitcher.py status

# Switch to slot 2 (graceful restart + restore active thread)
python3 engine/keyswitcher.py switch 2

# Add a new account via isolated browser login
python3 engine/keyswitcher.py add

# Use one banked rate-limit reset on slot 2 (spends it, cannot be undone)
python3 engine/keyswitcher.py use-reset 2

# Re-authenticate an expired slot without switching
python3 engine/keyswitcher.py relogin 2

# Cancel a running interactive add/relogin browser login
python3 engine/keyswitcher.py cancel-add

# Remove slot 2
python3 engine/keyswitcher.py delete 2
```

### Antigravity Engine (`engine/antigravity.py`)

```bash
# Check status, accounts, and quota breakdown
python3 engine/antigravity.py status

# Switch account across CLI and IDE (all targets)
python3 engine/antigravity.py switch <profile_id> all

# Switch account for CLI only or IDE only
python3 engine/antigravity.py switch <profile_id> cli
python3 engine/antigravity.py switch <profile_id> ide

# Start OAuth login for a new account
python3 engine/antigravity.py begin-login cli
```

---

## Requirements

- **macOS**: 13.0 (Ventura) or later (Apple Silicon M1-M4 & Intel x86_64).
- **Windows**: 10 or 11, 64-bit. Codex desktop is the Microsoft Store `OpenAI.Codex` app. Antigravity IDE lives in `%LOCALAPPDATA%\Programs\Antigravity`.
- **Xcode Command Line Tools** (macOS only): `xcode-select --install` (for `swiftc`).
- **Python**: 3.9+ (pre-installed on macOS; install from python.org on Windows).
- **Optional (macOS)**: Accessibility permissions for KeySwitcher (`System Settings -> Privacy & Security -> Accessibility`) to enable smooth Codex window reload (`Cmd+R`).

### Windows notes

- The frontend is a Python stdlib tray app (`app/windows/keyswitcher_app.py`), not the Swift menu bar binary.
- Codex desktop restart targets the Microsoft Store `OpenAI.Codex` package only. ChatGPT Classic is left alone.
- Antigravity CLI / vault credentials use Windows Credential Manager instead of the macOS Keychain helper.
- Engine CLI (`engine/keyswitcher.py`, `engine/antigravity.py`) is the same contract as on macOS.

---

## License

This project is licensed under the MIT License — see the [LICENSE](LICENSE) file for details.
