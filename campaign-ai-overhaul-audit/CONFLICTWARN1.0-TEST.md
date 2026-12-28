# CONFLICTWARN1.0 TEST (v38)

Scope: metadata-only compatibility warning. Game logic is byte-identical to v37.

Deliverable: `downloads/Campaign_AI_Overhaul-v38.zip`
(193,458 bytes, SHA-256 `f95abd408d3210e145fa42d80b512e9e45511c9a98e310f1287714a06af2205c`).
Install folder `Campaign_AI_Overhaul`, uid `campaign_ai_overhaul_v34` (unchanged).
Published v30-v37 archives are immutable (v37 SHA re-pinned in tests).

## Compatibility warning

Campaign AI Overhaul (fork of Coop AI Adjustments by Dhomie42) and the original
Coop AI Adjustments by Dhomie42 must not be enabled together. Simultaneous use of
both mods is **untested** and may cause errors or even prevent the game from
starting. Use one or the other. Coexistence is out of scope for now; it may be
revisited after the original mod updates.

The warning is delivered through two channels:

1. `mod_info.lua` description (shown by the mod manager), right after the fork
   notice: "WARNING: do not enable this mod together with the original Coop AI
   Adjustments by Dhomie42 - running both mods at once is untested and may cause
   errors or even prevent the game from starting. Use one or the other."
2. `mod_info.lua` metadata: `conflicts = { "coop_ai_mod_v21" }` (the original
   mod's uid), declaring the conflict to mod managers.

Note: how each particular game client treats the `conflicts` field is not
verified here; the description warning is the primary communication. No
coexistence testing was done and none is planned until the original mod updates.

## Changes

- `mod_info.lua`: version 38, description warning, `conflicts` entry.
- `Changelog.md`: `#CONFLICTWARN1.0 TEST (v38)` section.
- v37 build inputs for the historical builder are frozen under
  `tests/fixtures/releases/v37/` so v37 stays byte-reproducible.

## Tests

`python -m unittest discover -s campaign-ai-overhaul-audit/tests` -> **316 tests OK (18 env
skips)**. New: `tests/test_conflictwarn_archive.py` (metadata-only scope, v37
immutability, warning text + conflicts entry, live parity, reproducibility).
Evidence: `evidence/conflictwarn-archive-manifest.json`,
`evidence/conflictwarn-static-tests.txt`.
