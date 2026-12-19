# klipper-sapphire-tft

A Klipper module that brings the **stock touch screen** of the Two Trees Sapphire Pro and Sapphire Plus
back to life, **without flashing any custom firmware**.

> **Early stage. No code is published here yet.** See [Status](#status).

## Why

These printers ship with an MKS Robin Nano V1.x board (STM32F103) and a 3.5" MKS Robin TFT35 screen
(480 × 320, ILI9488 on the FSMC bus, XPT2046/HR2046 resistive touch). The screen is wired straight to the
board's microcontroller, so after switching to Klipper it stays dark: stock Klipper has no driver for it,
and the Raspberry Pi cannot reach it.

## How it works

The module runs on the Klipper host (e.g. a Raspberry Pi) and drives the screen through the
`debug_read` and `debug_write` commands that the standard Klipper MCU firmware already provides:

- the screen controller and the touch controller are reached through the MCU's peripheral registers;
- fonts are uploaded to unused MCU RAM, and the MCU's DMA copies glyphs to the screen;
- only the parts of the screen that change are redrawn, because the serial link is shared with motion.

The planned panel shows the printer state, temperatures, print progress and a few buttons, each of which
asks for confirmation before it acts.

Similar work: [FB5-klipperscreen-for-native-display](https://github.com/Aregus393/FB5-klipperscreen-for-native-display)
runs the full KlipperScreen on the same kind of screen, using a custom Klipper firmware and a UART link.
This project takes the other road: stock Klipper firmware, no flashing, a simpler UI.

## Status

The code is being developed and tested on a single Sapphire Pro and will be moved into this repository once
it checks the MCU's memory layout before writing to it. Until then there is nothing to install.

Later, maybe: an optional firmware-side driver for faster drawing.

## Safety

This module writes directly to the MCU's memory and peripheral registers while the printer is running.
A wrong address can disturb heaters, steppers or the MCU itself. When the code is published:

- use it only on the hardware listed above, and only with the Klipper firmware versions it was tested with;
- never leave a printer with this module unattended until you trust it;
- read the safety notes in the documentation before the first run.

There is no warranty: see the license.

## Development

After cloning, turn on the repository's git hooks once:

```sh
git config core.hooksPath .githooks
```

- `pre-commit` runs `scripts/check_privacy.py` on staged files. It looks for home paths, e-mail
  addresses, private IP addresses, `*.local` host names, MAC addresses and JPEG EXIF data. It also reads
  an optional private denylist kept outside the repository, at `~/.config/klipper-sapphire-tft/denylist.txt`.

Worktrees live in `.worktrees/<name>` at the repository root, whatever creates them. Claude Code is pointed
there by the `WorktreeCreate` and `WorktreeRemove` hooks in `.claude/settings.json`; a branch `feat/x` gets
the folder `.worktrees/feat-x`.

Personal BMAD settings (`_bmad/custom/*.user.toml`, gitignored) are changed only in the main checkout. BMAD
reads them from there in every worktree that has none of its own, so there is nothing to copy.

CI (GitHub Actions) runs markdownlint, an offline check of internal links, ruff and the privacy check with
gitleaks on every push and pull request. External links are checked weekly.

Planning follows the [BMAD Method](https://github.com/bmad-code-org/BMAD-METHOD). Its files under `_bmad/`
and `.agents/skills/` (linked from `.claude/skills/`) are third-party, MIT-licensed, and are committed so that
every clone and worktree has them. `skills-lock.json` pins their source commits.

## License

[GPL-3.0](LICENSE), the same as Klipper, because the module runs inside Klipper.

This is a community project, not affiliated with or endorsed by Two Trees, Makerbase (MKS) or the Klipper
project. Product names are used only to describe compatible hardware.
