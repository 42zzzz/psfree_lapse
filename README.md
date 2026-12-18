# PSFree + Lapse: PS4 Exploit Chain v2.3

> **PS4 firmware 7.00 – 9.60 · WebKit exploit + kernel exploit · Research use only**

<p align="center">
  <img src="psfree_lapse_2.04.png" alt="PSFree Lapse screenshot" width="537" height="588"/>
</p>

> ⚠️ **Legal Notice:** Jailbreaking or circumventing device security may be illegal in your jurisdiction. This repository is for research and educational purposes only. Use it solely on hardware you own. The authors accept no liability for damage, data loss, or legal issues arising from its use. This repository does not host or distribute exploit hosting services.

---

## Overview

A research-focused fork of [PSFree](https://github.com/kmeps4/PSFree) built for improved reliability across all supported firmwares. Key goals:

- **Higher success rate**: timing, error-handling, and GC stability improvements.
- **Broader compatibility**: `.mjs` modules converted to a single plain `.js` bundle that runs in PS4's partial-ES6 WebKit without module support.
- **Safer failure handling**: structured cleanup prevents kernel panics on retry.

---

## Requirements

| Requirement  | Detail                                                          |
| ------------ | --------------------------------------------------------------- |
| PS4 firmware | 7.00 – 9.60                                                     |
| Network      | PS4 and PC on the same LAN                                      |
| Python       | 3.8+ (for self-hosting)                                         |
| Payload      | A `payload.bin` HEN/homebrew file of your choice (not included) |

---

## Quick Start

**1. Clone the repo and add your payload**

```
git clone https://github.com/zaydan/psfree_lapse.git
cd psfree_lapse
# copy your payload.bin into the repo root
```

**2. Start the HTTP server**

```
# Windows
py -m server

# Linux / macOS
python3 -m server
```

The server prints the URL to open on your PS4, e.g.:

```
[*] started: http://192.168.1.5:8080/index.html
Open on your PS browser: http://192.168.1.5:8080/index.html
```

**3. Open the URL on your PS4 browser**

The page loads, caches assets on first visit, then runs the exploit automatically (5-second countdown).

> **First visit only:** the page redirects to `cache.html` to install the AppCache bundle. After it completes, it reloads automatically and runs the exploit.

---

## Self-Hosting Options

### Option A: bundled server (recommended)

```
py -m server                       # Windows
python3 -m server                  # Linux / macOS
python3 -m server --port 9090      # custom port
python3 -m server --root /path/to/dir
```

Prints lifecycle events as the exploit progresses:

| Event           | Meaning                                       |
| --------------- | --------------------------------------------- |
| `[*] started`   | Server bound, URL ready                       |
| `[>] requested` | Console fetched a file                        |
| `[+] served`    | `index.html` fully sent to console            |
| `[!] binloader` | `payload.bin` fetched, exploit in final stage |

Hides `.git/`, dotfiles, and `__pycache__` from the console. Serves `ps4jb.cache` with the required `text/cache-manifest` content type.

### Option B: stdlib one-liner

```
py -m http.server 8080             # Windows
python3 -m http.server 8080        # Linux / macOS
```

Navigate to `http://YOUR_PC_IP:8080/index.html` on the PS4 browser.

---

## Payload & BinLoader

- **`payload.bin` is not included.** Place your preferred Homebrew Enabler (HEN) or other payload in the repo root before serving. The recommended HEN is [GoldHEN](https://github.com/GoldHEN/GoldHEN): download the latest `goldhen.bin`, rename it to `payload.bin`, and place it in the directory.
- **BinLoader** activates on the **second run** (after the console is already jailbroken). It listens on port **9020** for an injected payload. Compatible injectors include [psx_payload_injector](https://github.com/zaydan/psx_payload_injector).
- Firmware 7.00–9.60 is covered by integrated PSFree kernel patch shellcodes and AIO patch sets.

---

## Customisation

**Background image**: replace `bg.jpg` in the repo root with any image (rename it to `bg.jpg`).

**Retry count**: if `make_aliased_pktopts` fails (rare), the exploit aborts cleanly so you can restart from the system menu. To allow more attempts, change `const pktopts_loopcnt = 1` in `bundle.js`.

---

## Repository Structure

```
psfree_lapse/
├── index.html          # Exploit page (served to PS4 browser)
├── cache.html          # AppCache install page (first-visit redirect)
├── ps4jb.cache         # AppCache manifest
├── bundle.js           # Full exploit chain (PSFree + Lapse, plain JS)
├── bg.jpg              # Background image (replace to customise)
├── payload.bin         # YOUR HEN payload goes here (not included)
├── server/             # Optional loader-aware HTTP server (Python, stdlib only)
    ├── interfaces.py   # PayloadProvider + Transport ABCs
    ├── providers.py    # StaticDirectoryProvider
    ├── transports.py   # HttpTransport
    └── __main__.py     # python -m server entry point
```

---

## Major Changes from PSFree

- **Removed all `.mjs` files**: converted to plain `.js` for cross-platform compatibility and simpler loading.
- **Sequential C-like execution**: code reorganized to linear flow for easier debugging and deterministic timing.
- **Rewrote `Number.isInteger()`**: reimplemented using arithmetic checks for compatibility with PS4's partial-ES6 WebKit.
- **Rewrote `hexdump()`**: fixed string/byte handling for PS4's WebKit environment.
- **Initialization guards**: variables checked before use to prevent undefined-state failures.
- **Deterministic global init**: global setup reordered to eliminate startup race conditions.
- **Explicit operator precedence**: added parentheses to prevent logic errors from ambiguous grouping.
- **Removed debug logs**: cleanup reduces side effects and improves runtime consistency.
- **Embedded `.elf/.bin` as hex arrays**: binary resources inlined to avoid load errors in constrained environments.
- **Modernized shellcode**: structural conventions from BD-JB source; utility function converts kpatch hex strings to byte arrays.
- **`fetch()` replaces `XMLHttpRequest()`**: modernized file-loading with promise-based control flow.
- **Removed `localStorage`/`sessionStorage`**: avoids cross-origin restrictions and quota issues in sandboxed WebKit.
- **Firmware auto-detection**: detects PS4 firmware version at runtime for conditional execution paths.
- **Al-Azif tweaks merged**: stability, compatibility, and workflow improvements; full 7.00–9.60 multi-firmware support including kernel patch + AIO fix `.bin` sets.
- **`jitshm` rework**: replaced `write_fd` aliasing with direct `exec_fd` usage for simpler JIT shared memory management.
- **Single-attempt `make_aliased_pktopts`**: removed retry loop that could cause kernel panic; now aborts cleanly on failure.
- **Finer kernel address leak resolution**: offset step reduced from `0x80` to `0x40` for better structure detection accuracy.
- **Simplified payload loader**: removed stub-based trampoline; switched to direct RWX payload execution.
- **GC handling improvements**: memory layout adjustments ensure index 0 is scanned during GC traversal, reducing unexpected object invalidation.
- **`doCleanup()` on failure**: BD-JB-inspired cleanup releases exploit resources before exit, allowing safe retry from system menu.

---

## ToDo

- Investigate Lapse Stage 3 to improve success rate

---

## Contributing

Pull requests welcome for bug fixes, UI improvements, or reliability improvements. Please test across at least one firmware version before submitting.

---

## License

AGPL-3.0: same license as the original PSFree repository. Review [LICENSE](LICENSE) before redistributing or modifying.

---

## Acknowledgments

- **ABC**: designer of PSFree and Lapse core software.
- [kmeps4](https://github.com/kmeps4) and [Al-Azif](https://github.com/Al-Azif): PSFree projects that inspired this fork.
- **ps4dev team**: continuous support and contributions to the PS4 research ecosystem.
- Everyone who tested across firmware versions and provided feedback.
- **Dr.Yenyen**: thorough testing across every supported firmware version.

---

## Contact

Open a [GitHub issue](../../issues) for questions or bug reports.
