# Dig Dug — Native Python arcade translation

Native Python translation of the Namco Rev 2 arcade game. This release does not require `digdug.zip`, MAME, or a Z80 interpreter. The engine uses decoded graphics, named data tables and native synthesized sound.

## Run on Windows

1. Extract the entire release into a folder, keeping `assets/` alongside `digdug.py` and `game_data.py`.
2. Install Python and pygame-ce if required: `python -m pip install -r requirements.txt`.
3. Double-click `Run Dig Dug.bat` (or run `python digdug.py`).

The ROM ZIP and `--rom` parameter are no longer needed. Existing `digdug_scores.json` may be copied from your previous installation.

## Controls and options

- Arrow keys: move. Space, left Ctrl or Z: pump.
- 5: coin; 1/2: one/two-player start. Hold pump and press Start on the continue screen to restart the previous round.
- F2: service settings; F3: reset; F5: pause; F10: bezel toggle; F11: fullscreen; F12: numbered PNG capture; Esc: exit.
- `--direct`: start directly in a one-player game.
- `--round N`: starting round (1–255); `--lives N`: 1, 2, 3 or 5; `--difficulty N`: 0–3; `--bonus-dip N`: original bonus-life setting (0,8,16,24,32,40,48,56).
- `--invincible`, `--freeze-enemies`: diagnostic gameplay options. `--no-continue`: disable continue.
- `--demo-sequence 1` or `--demo-sequence 2`: directly test either attract demo; corresponding batch files included.
- `--scale N`: window scale (1–6); `--mute`: disable audio output; `--audio-test`: test playback (also available as a batch file).
- `--scores-file PATH`: change the persistent BEST 5 file.

## F2 cabinet settings

Press F2 at any time to open the native settings screen (game and audio pause). Use Up/Down to select, Left/Right to change, and Enter to confirm. Select **SAVE AND RESET** to persist the choices to `digdug_settings.json` and restart the cabinet; F2, Esc, or CANCEL discards unsaved changes and resumes the previous state. The high-score file is unaffected. `--settings-file PATH` selects another settings file. Explicit command-line options override saved settings for that run; saving in the menu persists the displayed choices. `--allow-continue` and `--no-continue` override the saved continue setting.

The menu provides original lives, difficulty, bonus-life and continue DIP choices. The bonus labels automatically change with the five-life setting. CPU0 `$3A85` swaps the two hardware difficulty bits, so native banks 0,1,2,3 correspond to Easy, Medium, Hard, Hardest. The existing native defaults (3 lives, Medium, 20K/60K, continue enabled) are retained; the **MAME DEFAULTS** row selects Easy, 3 lives, 20K/60K and continue enabled, matching the MAME Namco Rev 2 driver configuration. This is a native configuration menu, not a reproduction of PCB self-test, coin ratios, cocktail mode or hardware diagnostics. AVI recording is deliberately excluded at the user’s request.

## Cabinet bezel

The supplied first artwork (The Bezel Project) is the only bezel included. Press F10 to toggle it in windowed or fullscreen mode, including in service mode. `--bezel` starts with the artwork enabled; `--fullscreen` starts fullscreen. Plain game-only presentation remains the default. The 16:9 artwork is fitted without stretching, with the native 7:9 game aspect ratio preserved inside its transparent opening. The bezel is scaled independently from the game, using nearest-neighbour scaling for the game pixels. F12 still captures the unaltered 224×288 framebuffer. No AVI recording is included.

## Data architecture

`game_data.py` contains 47 named tables: round layouts, speed parameters, score values, sprite/label descriptors, scripted input records and sound sequencer data. Source addresses are retained in selected table identifiers and comments for traceability, not as accesses to CPU program ROMs. `assets/` contains decoded 8x8 characters and backgrounds, 16x16 sprites, original tilemap indices and RGB/lookup palettes. The tilemap indices are data-only and retain the original bytes. The sound engine generates PCM from the extracted note sequences and waveform samples; no WAV recordings or CPU program images are included.

## Verification

Run `python -m unittest discover -q` in the extracted folder. The 93 headless regression tests pass without an external ROM archive. A separate migration comparison against V0.27 matched all 298 grouped checks: 255 starting-round framebuffer hashes and configuration values, all 21 isolated sound-cue PCM hashes and durations, both demo durations and sampled frames/continuous PCM, sampled title and first-life entrance frames/continuous PCM, and continue/congratulations/initials screens. Both demo durations remain 2,199 and 2,143 ticks. These are comparisons against our previous native build, not a new claim of exact MAME parity.

The user accepted the V0.30 bezel build on Windows. This cleanup was verified headlessly; no fresh Windows session was run. The prior documented IRQ scheduling and animation alignment differences remain. The user verified that both flat and rounded tunnel ends can occur in MAME when reversing near existing tunnels; no tunnel changes were made. See [Technical Deep Dive](docs/TECHNICAL_DEEP_DIVE.md) for the engineering review, evidence and known limitations.

## Attribution and distribution

Original Dig Dug graphics, sound and game data remain subject to their respective owners' rights. Removing the ROM ZIP dependency does not grant redistribution rights. This package is the standalone development/test build using the user's supplied reference data, not a determination that the original assets can be publicly redistributed. The supplied bezel is attributed to The Bezel Project; its redistribution permissions have not been independently verified. Review asset permissions before publishing to GitHub. See `THIRD_PARTY_LICENSE.txt` for the upstream MIT translation attribution.

## Additional diagnostic controls

- Page Up / Page Down: preview the next / previous round during gameplay (replaces that player's scene).
- Tab: cycle background-map bank during gameplay.
- `python digdug.py --round 10 --png round10.png`: export a headless starting-round image.
- `python digdug.py --test-move down --frames 100 --png movement.png`: headless movement diagnostic.
- `--frames N` without headless options limits the interactive session to N unpaused frames.
- `--map 0..3`: override the background-map bank for diagnostics. `--help`: list all options.

## Repository layout

Runtime modules and Windows launchers are in the root; `assets/` holds decoded graphics, `tests/` holds the regression suite, and `docs/` holds the technical review. `requirements.txt` lists the sole interactive dependency. Generated settings, scores, captures and Python caches are ignored by Git. No AVI recording, raw ROM files, or development captures are included.
