# Dig Dug — Technical Deep Dive
Native Python arcade translation | December 2026

## DIG DUG
*Native Python arcade translation | Engineering review*

![The final cabinet presentation. The game framebuffer remains 224 × 288; the artwork is a separate display layer.](images/cabinet-preview.jpg)
*The final cabinet presentation. The game framebuffer remains 224 × 288; the artwork is a separate display layer.*

Namco Rev 2 • Original 1982 arcade design • Native Python reconstruction

A preservation-oriented study of tile-based excavation, scripted play, fractional motion, three-voice audio and arcade cabinet behaviour. The original game is reconstructed as Python state machines and named data records rather than by executing its Z80 programs.

| 93 | 298 | 98.746% |
| --- | --- | --- |
| Headless regression tests passed | Historical standalone migration checks passed | One measured MAME demo frame matched |

Final clean package, December 2026. Based on the user-approved V0.30 build. A ROM-independent runtime is not equivalent to permission to redistribute original game assets.

## 01 / Scope and evidence
*What the project preserves — and what it does not*

The aim was to retain the arcade rules, original visual vocabulary, timings and sound behaviour without a CPU interpreter. The translation began with a ROM-backed visual workbench; gameplay routines were translated incrementally, checked against original data and MAME recordings, then separated from the ROM archive in V0.28.

### Reading this review

| Evidence level | Meaning |
| --- | --- |
| Source-derived | Original Rev 2 routine addresses and data tables, interpreted with the Rust reference translation. |
| Measured parity | A specified image or signal comparison, with the reference and scope stated. |
| Native regression | Tests of the Python implementation; not proof of original hardware timing. |
| User observation | Interactive Windows/MAME checks reported during development. |
| Known limitation | Documented approximation, omitted diagnostic feature or unverified timing. |

### Contents

| Section | Page |
| --- | --- |
| Architecture and scheduler | 3 |
| Rendering and level construction | 4 |
| Movement and excavation | 5 |
| Enemies, harpoon and collision | 6 |
| Rocks, scoring and progression | 7 |
| First-life entrance and cabinet | 8 |
| Attract mode and recorded inputs | 9 |
| Sound synthesis | 10 |
| Service settings and presentation | 11 |
| Parity evidence and limits | 12 |
| Release structure and references | 13 |

Source addresses use hexadecimal $ notation and refer to the original Namco Rev 2 program, not to executable memory in the final Python package.

## 02 / Architecture and scheduler
*Three original processors; one native frame-oriented engine*

```mermaid
flowchart LR
  n0["Original CPU0 — Game state / enemies"] --> n1
  n1["Original CPU1 — Player / tile logic"] --> n2
  n2["Original CPU2 — Audio sequencer"]
```
*Original program responsibilities (conceptual; not a hardware wiring diagram).*

```mermaid
flowchart LR
  n0["Keyboard / scripts — Cabinet state"] --> n1
  n1["Scene.tick() — Native simulation"] --> n2
  n2["RGB + PCM — Display / mixer"]
```
*Native design: shared Python objects replace shared CPU RAM and device handshakes.*

| Native module | Responsibility |
| --- | --- |
| digdug.py | Assets, Scene, round construction, RGB rendering, CLI and loop. |
| cabinet.py / attract.py | Coin/start, player alternation, continue, title and instruction scripts. |
| player.py / pump.py | Direction, fractional motion, digging, tether and inflation. |
| enemy.py / rocks.py | Slot scheduling, movement, ghosting, flame, rock physics. |
| life.py / progression.py / bonus.py | Entrance, death, escape, vegetables, next round, extra lives. |
| sound.py | Three-voice synthesis and pygame mixer adapter. |
| highscore.py / service.py / display.py | Persistent records, DIP settings and presentation. |

### Frame ordering is an explicit translation choice

The loop targets 60.6060606 Hz. Normal gameplay checks bonus/clear/death state, processes the pump and allowed player movement, then rocks, enemies, collision and progression. Demo mode runs rocks and enemies before pump/collision/player movement, reflecting CPU0 $09E6 and the subsequent CPU1 work. The original CPU0 $1F00 visits alternating enemy and rock slots. Python preserves the slot policy, not exact interrupt phasing.

Audio is generated twice per video tick. Rendering does not advance the simulation. Cabinet HUD overlays are applied to a temporary foreground state and restored after rendering.

## 03 / Rendering and level construction
*The earth is a tilemap, not a freehand bitmap*

| Asset | Decoded organization |
| --- | --- |
| characters.bin | 128 characters × 8 × 8, 8,192 bytes |
| backgrounds.bin | 256 background tiles × 8 × 8, 16,384 bytes |
| sprites.bin | 256 sprites × 16 × 16, 65,536 bytes |
| tilemaps.bin | 4 × 1,024 tile indices, 4,096 bytes |
| palette.json | RGB palette and sprite/background colour lookup tables |

The visible frame is 28 × 36 tiles = 224 × 288 pixels. A 1,024-byte foreground map preserves the original rotated address layout. For the central display rows, address = (29 − column) × 32 + row − 2. Separate mappings cover the two HUD rows at each edge.

```mermaid
flowchart LR
  n0["Background tile — + colour bank"] --> n1
  n1["Foreground character — + foreground pen"] --> n2
  n2["Sprite CLUT — + flip / position"]
```
*Pixel composition: background first, nonzero character pen overrides it, then sprites in layer order.*

The game uses 15 distinct layout records. Rounds 1–15 select those records directly; subsequent rounds use indices 11 + (round & 3), cycling rounds 12–15 layouts. Terrain colours rotate in four-round groups over a 12-round cycle. Packed actor coordinates decode as x = ((b << 4) & 255) + 1, y = b & 240.

CPU0 $17AE, $18AC/$1928 and $190A/$1919 define field setup and the centre shaft. In the native preview the shaft is already cut; the first-life entry restores the original uncut tiles before animating. Sprite coordinates translate to screen x − 17, y + 16.

Sprite transparency is CLUT index 31, not the colour black. Earlier rock-shatter comparisons exposed an incorrect blue palette weight; the corrected weights are 81/174. Sprites $74/$75 matched opaque pixels in MAME frames 4320/4360 without reversing either half.

## 04 / Movement and excavation
*A byte accumulator, four-way turns and tile end caps*

The original direction codes are 0 up, 2 right, 4 down and 6 left. Turns are accepted on the appropriate 16-pixel grid (surface y = 8 is special). Movement is quantized in two-pixel steps. CPU1 $111F supplies $40 in dirt and $50 in a tunnel: subtract the speed from an 8-bit accumulator and move on borrow. This yields nominal average speeds of 0.5 and 0.625 pixels per tick respectively when unobstructed.

| Operation | Original routine / native treatment |
| --- | --- |
| Footprint | CPU1 $1393/$13CB: sample four tiles; add 6 to x/y for right/down. |
| Front carving | $140A: writes directional edge tiles; perpendicular crossings can become $0C. |
| Back carving | $14EF/$157B: cap the previous footprint only when bit 0 permits. |
| Turn timing | $118F: reset accumulator on normal turns; retain it for demo turns. |
| Excavation score | CPU0 $1D0D: dirt flags coalesce; 10 points per second eligible event. |

### The black mask is a sprite

CPU0 $1B2E selects sprite $38, colour $06. CPU1 $02B1 tests the existing-tunnel flag and removes the mask when walking. The Python renderer therefore draws the opaque black excavation sprite only during dirt contact. It follows the player without modifying the tilemap. This fixed the stray black pixels seen when walking in pre-dug tunnels.

<img src="images/tunnel-reversal.png" width="144" alt="tunnel-reversal.png"> <img src="images/title-reference.png" width="144" alt="title-reference.png">
*Left: user-reproduced flat tunnel join. Right: reference title frame illustrating original character-based excavation.*

A downward cut followed by reversal can leave a rounded cap in fresh earth or a flat join near an existing tunnel. The user reproduced the flat join in MAME with invincibility. The original $157B conditions are retained; no cosmetic smoothing was introduced.

## 05 / Enemies and harpoon
*Tile-aware AI and a stateful weapon*

### Monster movement

Pooka occupy slots 0–3; Fygar occupy slots 4–7. The CPU0 $1F00 scheduler updates four slots each tick, alternating groups. Enemy speed uses four difficulty banks, a 16-entry bank stride, and round-index clamping. Six additional parameters come from CPU1 $1C3E; base speed comes from $1BFE, with a saturating late-round increase above round 30. The 16-bit pseudo-random state uses seed = (5 × seed + 1) & 65535.

Normal movement tests current and forward tile pairs against directional tile sets. Ghost movement uses a target latch, cooldown and grid-based re-entry. The downhill bias of 30 from CPU0 $32EE applies from round four, or throughout autoplay. This is a fixed fractional speed adjustment, not gravity integration.

### Harpoon and inflation

```mermaid
flowchart LR
  n0["Launch — $32 / $36"] --> n1
  n1["Extend / hit — Dirt checks"] --> n2
  n2["Attach / pump — Or deflate"] --> n3
  n3["Pop / score — Cleanup"]
```
*Pump state sequence. A missed or obstructed shot clears without attachment.*

CPU0 $0DA2–$1209 and $2531 provide the cable, hitbox, pump and deflation logic. Launch and held-button bits are separate in the recorded streams. A demo launch starts at $36 instead of $32, giving four extra pre-extension ticks. CPU1 $01C0 skips player movement while the extension flag is set. Applying this gate to both normal and demo play fixed an important behavioural and timing discrepancy.

| Depth band | Pooka / vertical Fygar | Horizontal Fygar |
| --- | --- | --- |
| 1 (surface) | 200 | 400 |
| 2 | 300 | 600 |
| 3 | 400 | 800 |
| 4 (deepest) | 500 | 1,000 |

Fygar flame clearance uses paired tiles and the original range/probability tables ($2A07, $32D0, $2ED4). Collision follows the translated Manhattan-distance and flame tests ($134E/$155F). Inflation, crushing and death carry their own state and timers.

## 06 / Rocks, vegetables and progression
*Why dropping a second rock matters*

```mermaid
flowchart LR
  n0["Supported"] --> n1
  n1["Wobble"] --> n2
  n2["Fall — 8 px / update"] --> n3
  n3["Shatter / score"] --> n4
  n4["Drop count"]
```
*A rock is counted after its shatter state completes, not when it first starts falling.*

CPU0 $1F75–$2329 and $290C define support tests, end-cap corrections, timed wobble, falling and victim scoring. The scheduler services one or two rock slots per tick according to phase. Rocks can crush multiple monsters or the player. A crushed monster is detached from the pump. Dropped rocks remain removed on respawn.

| Victims | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Points | 1,000 | 2,500 | 4,000 | 6,000 | 8,000 | 10,000 | 12,000 | 15,000 |

### Bonus vegetable: a reward for deliberate risk

When two drops have completed, progression.py latches a single centre bonus for that round. It stays available for 600 video ticks (approximately 9.9 s). Reaching the centre triggers collection and its score display. No enemy needs to have been crushed for the bonus to appear.

| Round | Points | Round | Points |
| --- | --- | --- | --- |
| 1 | 400 | 8–9 | 3,000 |
| 2 | 600 | 10–11 | 4,000 |
| 3 | 800 | 12–13 | 5,000 |
| 4–5 | 1,000 | 14–15 | 6,000 |
| 6–7 | 2,000 | 16–17 | 7,000 |
|  |  | 18+ | 8,000 |

The remaining monster triggers escape mode ($1967); the native surface exit opens after 32 ticks. No points are awarded for escaping monsters. Round clearance waits for pop, crush, rock and score-display state to settle ($0949). Sound cue 8 supplies the delay before the next field. Score, spare lives and extra-life threshold state carry forward. Round 256 is intentionally not modeled.

## 07 / Entrance and cabinet
*Music is a synchronization event, not decoration*

![Restored entrance sequence, generated during V0.27 development. The shaft is cut by the moving player, not drawn in advance.](images/entrance-sequence.png)
*Restored entrance sequence, generated during V0.27 development. The shaft is cut by the moving player, not drawn in advance.*

CPU0 $1B2E starts a first-life player at ($B1,$08). CPU1 $0117 selects the recorded $0487 input stream: surface walk to the left, downward excavation, turn right at the centre ($71,$80). Enemies remain stationary, the pump is inactive and the entrance does not add score. The opening tune occupies 385 native video ticks; the additional READY delay is 120 ticks ($05C7). Later lives and rounds spawn at the centre. Each player has an independent first-entry flag.

The final neutral segment in the native script completes one missing two-pixel grid step and the right turn. This is a documented clock-alignment adaptation. The settled READY image matched MAME gameplay frame 1110 in the V0.27 comparison; that does not imply exact frame-by-frame entry timing.

```mermaid
flowchart LR
  n0["Title / coin"] --> n1
  n1["Game / P1 ↔ P2"] --> n2
  n2["Game over — Cue 3"] --> n3
  n3["BEST 5 if eligible"] --> n4
  n4["Continue / title"]
```
*Native cabinet lifecycle. Each player owns a Scene, preserving terrain, score, actors and remaining lives between turns.*

The factory BEST 5 table comes from CPU1 $1EDE; CPU0 $32F0–$3574 and $35E7–$371A inform entry/rendering. Left/right cycle initials; pump accepts each character. JSON stands in for EAROM, using validated five-row records and atomic replacement. Existing equal scores retain priority in the native comparator; exact arcade tie/order timing remains outside measured parity.

## 08 / Attract and continue
*Replaying original controller data rather than invented gameplay*

Title animation uses CPU1 $059C/$0BF6 and original actor scripts. Explicit $0C4F tile writes close the surface and round the lower title excavation. The title-to-character transition uses a yellow/blue fill with a black logo window and a rising wipe; timed character labels, pump demonstrations and BEST 5 follow.

Both original gameplay input streams ($166D and $15E3) contain command/duration records. In native autoplay, the real field uses round 3 (CPU0 presets 2 then increments at $19A3), difficulty bank 2, no round flowers, and a displayed round inherited from the last real P1 game. Attract does not modify saved scores.

| Native demo | Duration to BEST 5 | End condition |
| --- | --- | --- |
| Sequence 1 | 2,199 ticks / 36.28 s | Stream-end fallback |
| Sequence 2 | 2,143 ticks / 35.36 s | One remaining enemy |

Before the harpoon lock fix, premature movement produced early deaths. Both final streams survive without invincibility or artificial enemy offsets. Exact arcade trajectories and termination timing are not established.

<img src="images/continue-zero.png" width="144" alt="continue-zero.png"> <img src="images/continue-one.png" width="144" alt="continue-one.png"> <img src="images/continue-two.png" width="144" alt="continue-two.png">
*Continue prompts: zero credits / one credit / two credits. All three reference states match pixel-for-pixel (two-credit screenshot rechecked in the clean release).*

CPU0 $1DEC–$1EFF: a 16-second BCD countdown includes 00 and a 30-tick heading blink. Holding pump and pressing Start spends credits and starts the previous round with fresh score and lives. Start alone starts a new game. Cue 3 finishes before transition; two-player restoration and original high-score/continue ordering have not been independently verified.

## 09 / Audio
*A native Namco-style three-voice waveform sequencer*

```mermaid
flowchart LR
  n0["Sound requests — Game events"] --> n1
  n1["Track descriptor — Note / duration"] --> n2
  n2["3 phase accumulators — Waveform × volume"] --> n3
  n3["48 kHz PCM — Mixer queue"]
```
*The sound engine reconstructs audio from data; it does not play captured WAV recordings.*

CPU2 $00B6, $034E, $0391 and $04D5 inform the original sequencer. The 21 cue descriptors select note streams, voice assignments, pitch banks, tempo, waveform IDs and volume decay. The source streams terminate with $FF; $C0 is a silent note. Eight 32-sample waveform tables supply the WSG signal.

| Native audio parameter | Value |
| --- | --- |
| Phase model | 96 kHz-equivalent stepping, 20-bit phase wrap |
| Output | 48,000 Hz signed 16-bit PCM |
| Per video frame | 2 × 396 samples = 792 mono samples |
| Mix | Three active voice contributions, scaled and clipped |
| SDL playback | Fixed stereo (duplicated mono); mono fallback |

Opening, round-clear, congratulations, game-over and extra-life cues have explicit priority. Walking music advances only while requested and retains its note position when stopped. The engine can start an idle cue after the inactivity countdown. Pump, rock and enemy events request effects through Scene.sound_event().

The initial Windows playback bug was a mismatch between the expected mono mixer format and the actual format. The stereo adapter fixed the silent queue; a failed device open is now reported rather than silently ignored. F5 and F2 flush the audio queue when pausing. --mute suppresses output without shortening gameplay timers.

### What the audio tests establish

V0.28 migration matched all 21 isolated cue durations and PCM hashes against V0.27, plus sampled continuous playback. Current tests cover track termination, walking resume, priority, PCM generation and mocked mixer integration. This proves internal continuity, not sample-exact agreement with analogue arcade output or every SDL device.

## 10 / DIP settings and display
*Native convenience, original gameplay choices*

<img src="images/service-menu.png" width="144" alt="service-menu.png"> <img src="images/best-five.png" width="144" alt="best-five.png">
*Native F2 settings (left) and BEST 5 display from the project (right).*

The F2 screen is a native configuration menu, not the PCB self-test. It pauses game and audio, allows changes with the cursor keys, and saves through a cabinet reset. Cancel restores the previous state. Settings are stored in digdug_settings.json; explicit CLI options override saved values. High scores are unaffected.

| DSWA field | 1 / 2 / 3 lives | 5 lives |
| --- | --- | --- |
| 0 | None | None |
| 8 | 20K, 70K, every 70K | 20K, 60K only |
| 16 | 10K, 50K, every 50K | 30K, 80K, every 80K |
| 24 | 20K, 60K only | 20K only |
| 32 | 10K, 40K, every 40K | 20K, 60K, every 60K |
| 40 | 10K, 40K only | 30K, 70K only |
| 48 | 20K, 60K, every 60K | 20K, 50K only |
| 56 | 10K only | 30K only |

CPU0 $3A85 swaps the raw difficulty DIP bits: native banks 0/1/2/3 correspond to Easy/Medium/Hard/Hardest. The validated native default is Medium, 3 lives, 20K/60K, continue enabled; the MAME-default preset changes difficulty to Easy. Extra-life checks stop at 900,000 and display at most nine spare icons.

The selected 1920 × 1080 artwork is fitted independently from the game. Its safe 7:9 opening is (564,31,791,1017). F10 toggles artwork; F11 toggles fullscreen; game pixels use nearest-neighbour scaling. F12 saves a numbered native PNG without artwork. AVI recording was explicitly excluded.

## 11 / Parity and remaining limits
*Evidence, not a blanket claim of cycle accuracy*

![Historical V0.21 MAME frame 2760 comparison. Diagnostic alignment is not a production offset.](images/demo-comparison.png)
*Historical V0.21 MAME frame 2760 comparison. Diagnostic alignment is not a production offset.*

| Comparison | Result / scope |
| --- | --- |
| Initial demo frame 2760 | 63,703 / 64,512 pixels (98.746%); 809 differences confined to five enemy sprites. |
| Diagnostic alignment | 100% after aligning positions by 4–6 px, poses and one flip; no offsets shipped. |
| Title HUD / continue | 224×16 title HUD and three credit-state continue screens match their respective references. |
| Settled READY (V0.27) | 64,512 / 64,512 pixels against MAME gameplay frame 1110. |
| Standalone migration (V0.28) | 298 grouped comparisons vs V0.27, including 255 round starts and 21 cues. |
| Final cleanup | 93 tests passed; user accepted V0.30 Windows bezel build. |

The likely scheduling contribution is the original CPU0 $1F00/$2339/$1BAF update and sprite-copy sequence versus CPU1 input/motion VBlank processing. The exact cycle-level cause of the initial demo mismatch is not established. The native frame scheduler deliberately avoids simulating bus contention and IRQ phase.

Open limits: complete MAME trajectories and exact audio overlap/timing, original two-player continue/high-score ordering, and full hardware diagnostics. Round 256, coin-ratio/cocktail options and AVI are not implemented. Flat tunnel endings were reproduced in MAME and are not a defect. The cleanup itself was tested headlessly, not in a fresh Windows SDL session.

## 12 / Release and references
*A clean repository, not an archive of development builds*

| Path | Purpose |
| --- | --- |
| digdug.py and runtime modules | Native engine and cabinet implementation; stable names. |
| assets/ and game_data.py | Decoded graphics and named source-derived records. No executable ROM images. |
| tests/ | 17 regression modules, 93 tests; run python -m unittest discover -q. |
| docs/ | Markdown technical review and supporting evidence images. |
| README.md / requirements.txt | Run guide, CLI, controls and pygame-ce dependency. |
| ASSET_NOTICE.md / THIRD_PARTY_LICENSE.txt | Attribution and redistribution limitations. |

### Repeatable checks

Extract the package into an empty folder. Run python -m unittest discover -q; use python digdug.py --round 1 --png round1.png for a headless render. Run Dig Dug.bat launches the cabinet; the two demo batch files and audio-test launcher remain useful diagnostics. Generated scores/settings/captures and caches are excluded by .gitignore.

### Primary technical references

Namco Rev 2 program and data supplied by the user (dd1a.1–dd1a.7 and waveform/graphics PROMs); user-supplied MAME gameplay and attract recordings and screenshots.

Suspence00 / digdug-decomp, MIT reference translation: https://github.com/Suspence00/digdug-decomp — decomp.rs, player/tunnels.rs, audio.rs and associated modules.

MAME Namco driver: https://github.com/mamedev/mame/blob/master/src/mame/namco/digdug.cpp — original machine/DIP definitions. Historical manufacturing archive: https://github.com/historicalsource/dig-dug — contextual reference, not the primary disassembly.

### Publication boundary

The game artwork, extracted data, sounds and bezel remain subject to their respective owners’ rights. A standalone build is supplied for local preservation research and testing; the MIT notice covers the reference translation only. Public GitHub redistribution of original assets requires permission or replacement. No blanket license has been selected or repository published on the user’s behalf.
