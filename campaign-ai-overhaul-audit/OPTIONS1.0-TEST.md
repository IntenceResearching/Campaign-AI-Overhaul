# OPTIONS1.0 TEST (v37)

Scope: rebuild the lobby options into three CAIO families plus the CAIO Difficulty
preset, rework log output, set the standard behavior defaults, and answer the two
observed-behavior questions from the v33-era game log (game_28247420).

Deliverable: `downloads/Campaign_AI_Overhaul-v37.zip`
(193,153 bytes, SHA-256 `75e0bd194eaedb39f2ee420650ed17058a953c7b1bc4e1c4bc47be7866dda582`).
Install folder `Campaign_AI_Overhaul`, uid `campaign_ai_overhaul_v34` (unchanged).
Published v30-v36 archives are immutable (v36 SHA re-pinned in tests).

## 1. Lobby option families

Order in the lobby: CAIO Difficulty, then CAIO:OPT, CAIO:LOG, CAIO:DEBUG.

| Family | Controls | Options |
| --- | --- | --- |
| CAIO Difficulty | master preset overriding the CAIO:OPT behavior settings | Custom (default) / Easy / Medium / Hard / Ultrahard |
| CAIO:OPT | real gameplay systems | factory auto-upgrade, non-factory structure auto-upgrade, minimum engineer staff, bonus engineers per factory, bonus construction guard, pool-first, assist limit, extra attack batches, cheats (AI cheats, nukes, economy/build multipliers, construction delay) |
| CAIO:LOG | what the mod writes to the game log | Game event log level: Compact (default) / Full / Disabled |
| CAIO:DEBUG | debug subsystems (troubleshooting only) | engineering & platoon diagnostics, engineer attack trace, assist decision diagnostics, attack lifecycle trace, engineer census, transport diagnostics |

Standard defaults (CAIO:OPT):
- Idle factory auto-upgrade: **Enabled**
- Idle non-factory structure auto-upgrade: **Enabled**
- Minimum base engineer staff: **at least 6**
- Bonus factory engineers: **2 per factory**

Log defaults (CAIO:LOG / CAIO:DEBUG):
- Compact is on by default and keeps bounded operational events: structure and
  factory upgrade orders/completions, bonus loans, staff changes, attack-pressure
  key events, unit replacement and objective migration records, warnings.
- **Full** is the explicit opt-in for full-size logs: everything above plus every
  enabled CAIO:DEBUG stream and the periodic counter samples.
- All CAIO:DEBUG subsystems are **Disabled** by default and only write at Full.
- Disabled: the mod writes nothing to the game log.

Expected size effect: the reviewed v33 game log carried ~127,000 mod lines
(73k engineering/platoon samples + 27k attack lifecycle + 11k census + event
streams). With defaults (Compact, debug off) a comparable game keeps only the
bounded event streams (order of 10^2-10^3 lines); Full restores the complete
output on demand.

## 2. CAIO Difficulty

Custom (default) uses the CAIO:OPT values exactly as configured. The presets
override them regardless of the configured values (`lua/CAIOResolve.lua`):

| Preset | Engineer staff min | Bonus eng. / factory | Non-factory upgrades | Factory upgrades | Extra attack batches (enemy AI) |
| --- | --- | --- | --- | --- | --- |
| Custom | as configured | as configured | as configured | as configured | as configured |
| Easy | 2 | 0 | off | off | off |
| Medium | 4 | 1 | on | off | off |
| Hard | 6 | 3 | on | on | +1 batch after a sampled full loss |
| Ultrahard | 6 | 8 | on | on | +2 batches (double aggression) |

Aggression rides the existing attack-pressure module (queued batches through the
stock AttackManager); the AttackManager dispatch itself is untouched. The
Custom-mode side scope option ("Extra attack batches after full loss") applies
only while CAIO Difficulty is Custom.

## 3. Standard structure upgrades - verified from game_28247420

The answer is yes: every standard upgrade chain that exists in the vanilla
blueprints and had eligible structures on the map fired. Data: 27 ordered / 24
completed upgrades across the Armies, plus the mission save unit inventory
(4,210 placed units) and blueprint checks.

| Chain | Vanilla? | Evidence in log | Map inventory |
| --- | --- | --- | --- |
| Shield T2->T3 (`*b4202->*b4301`) | yes (the only shield chain; no T1 shields exist) | 8 orders (xsb x5, ueb x2, uab x1), all three factions | 26 T2 shields placed |
| Mass extractor T2->T3 (`*b1202->*b1302`) | yes | 3 orders (`uab1202->uab1302`) | 5 T2 mexes placed (no T1 mexes exist on this map) |
| Radar T2->Omni (`*b3201->*b3104`) | yes | 3 orders (xsb/ueb/uab), all three factions | 6 T2 radars placed (no T1 radars) |
| Power generators | **no vanilla upgrade chain** (T1/T2/T3 are built separately; UEB1101/UEB1102 have no UpgradesTo) | none expected | 81 T1 + 45 T2/T3 plants |
| Mass fabricators | **no vanilla chain** (UEB1303 has no UpgradesTo) | none expected (BrewLAN adds its own) | 25 placed |
| BrewLAN eco chains (1301/1302/1303 -> s\*b1311/1312/1313) | from the BrewLAN mod | 13 orders | eligible bases present |

The mex T1->T2 and radar T1->T2 chains exist in the blueprints (`uab1103->
uab1202`, `3101->3201`) and use the same logic; this map simply places no T1
mexes or radars, so they had nothing to upgrade. The remaining 3 of 27 orders
were still in progress at the end of the log (24 completed).

## 4. "Dialog every 13 seconds" and "mexes across the map"

From the same log and the shipped code:

- There is no 13-second UI/dialog event in the log (UI dialogs are not logged).
  The only ~12-13 s rhythm the log shows is diagnostic sampling of some platoon
  handles plus the ~15 s assister rebalance cycle, and the log itself carried the
  huge diagnostic streams described above. The recurring diagnostic sampling and
  its churn is now off by default (CAIO:DEBUG off, Compact logs), which removes
  the recurring mod-side activity of that period. If a visible popup still
  recurs on v37, please note what the popup shows (objective banner, chat line,
  error dialog) or send a screenshot - the log alone cannot identify a UI popup.
- "Sends mex-engineers to capture across the map": the mod assigns mass-point
  jobs through the mission-wide MapMassPoints zones (nearest by X/Z straight
  line). This is the mission-wide expansion behavior that was previously
  confirmed as intended. It is unchanged in v37; if you want it limited to a
  radius around bases, that is a separate decision to make.

## 5. Source/archive drift reconciliation

The audit found the published v36 archive and the source tree had diverged: the
archive menu used the old single `CoopDiagnosticMode` selector plus
`CoopAttackPressure`, while the source menu used the granular diagnostics family;
five diagnostic modules differed only in their gate; the attack pressure module
and its six hook integrations plus `GenerateNaval.lua` existed only in the
archive. v37 ships one coherent set:

- Menu + diagnostic modules: source (granular, now renamed families and gated on
  CAIOLogLevel).
- Attack pressure integration files + GenerateNaval: archive versions (now also
  present in the source tree); `CoopAttackPressure.lua` gains the difficulty
  boost and the new log gate.
- `lua/CAIOResolve.lua` is new.

## 6. Tests

`python -m unittest discover -s campaign-ai-overhaul-audit/tests` -> **311 tests OK (18 env
skips)**. New: `tests/test_options_archive.py` (families, defaults, difficulty
table, log gates, debug-gate, archive build reproducibility, source parity).
Updated: defaults assertions (staff 6, 2 per factory, debug family off), frozen
v36 metadata fixtures for the credits builder, v37 version pins.
Evidence: `evidence/options-archive-manifest.json`, `evidence/options-static-tests.txt`.
