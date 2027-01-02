Changelog
#RELEASE1.33 (v86 trial)
- Remove chain-name heuristics from scoped route selection; retain each rejected candidate and surface observer boundary errors without interrupting production.

#RELEASE1.32 (v85 trial)
- Separate missing, unsupported, out-of-area and unreadable local tasks. Preserve stock patrol stop and move-to commands; identify the reviewed custom move handler by module and function.

#RELEASE1.31 (v84 trial)
- Use the FAF sim ScenarioUtilities module for route validation and dispatch. v83 silently rejected chains on import failure.

#RELEASE1.30 (v83 trial)
- Scope additional CAO squad orders and formation to the production site. Borrow only a recently observed local attack move/patrol task in the same mission phase; never pick a global chain or attack an arbitrary fallback target.

#RELEASE1.29 (v82)
- Fix Sergeant factory completion registration: FAF requires a category before invoking the observer. No route changes.

#RELEASE1.28 (v81)
- Sergeant: passive campaign production observations (site gates, dispatch attempts, factory start/completion pairs, formed membership and upgrade tracking). Candidate matches do not prove production ownership. No change to squad recipes, queues or stall policy.

#RELEASE1.27 (v80)
- CAO T2 land squad builders accept a T2 or T3 land factory. The primary factory must still pass PBM CanBuildPlatoon; scenario builders, air/naval conditions and campaign cheats are unchanged.

#RELEASE1.26 (v79)
- Keep the mod option export populated so FAF can attribute inherited cheat options to enabled CAO during launch filtering. Keep stock-list and dialog deduplication. No buff or scenario changes.

#RELEASE1.25 (v78)
- CAO air rotation skips T2 torpedo bombers and T3 anti-navy bomber candidates when no enemy naval unit is reported. Other bomber candidates remain eligible. Scenario builders, reactive AI and patrol orders are unchanged.

#RELEASE1.24 (v77)
- Ignore numeric registry keys when selecting squad blueprints. Isolate native CanBuildPlatoon errors during candidate selection and final recheck; report builder/stage without stopping production.

#RELEASE1.23 (v76)
- Read live factory tech categories for deterministic squads; do not report an unreadable tier as an empty factory list. PBM construction gates and routes unchanged.

#RELEASE1.22 (v75)
- Report the first deterministic selection rejection per army/domain and changes of reason. Includes trapped Lua errors; no change to production or routing policy.

#RELEASE1.21 (v74)
- Use one-based FAF faction indices when resolving deterministic squad blueprints. No changes to patrols, priorities, or factory dispatch. In-game validation pending.

#RELEASE1.20 (v73)
- Re-issue of the v72 clean base under a new UID/version, opening the reconstruction series. Content is byte-identical to v72: the attack pressure / revenge mechanic stays removed (no `CoopAttackPressure.lua`, 16 lobby options, four-field difficulty presets, stock AttackManager dispatch); since v72 only the version metadata moved. The mechanic will be reconstructed from this base; see `coop-ai-audit/PRESSURE-REVENGE-REVERSE-SCAN.md` (intent vs achieved logic, gaps R1-R9) and `coop-ai-audit/COOP-ATTACK-PRESSURE-REVENGE-MAP.md` (connection map of the removed v71 mechanic).
- Changed entries against the v72 baseline are exactly `Changelog.md` and `mod_info.lua`; no entries removed. No in-game confirmation yet: after installing v73 the dialog must show the two pressure/revenge options gone (16 CAIO options, `caio_keys=16/16` in the log) and the lobby must open normally.
- New UID `campaign_ai_overhaul_73`, version 73. Keep exactly one copy of the mod in `mods`; remove leftover folders from earlier releases.
#RELEASE1.19 (v72)
- The attack pressure / revenge mechanic is removed entirely - clean base for its later reconstruction as one mechanism instead of two layered ones. Deleted `lua/CoopAttackPressure.lua` and the lobby options `CoopAttackPressure` (scope) and `CoopAttackPressureRevenge` (count); 16 options remain. Difficulty presets no longer carry the two fields and `CAIOResolve.Boost()` is gone (`Apply()` writes the remaining four preset fields as before). The AttackManager hook returns to the stock dispatch path - no `PrepareBatch`/`BatchFormed`, no cohort observer `Start`, no revenge fork; the OpAI child-count hooks and `GenerateNaval` keep their stock conditions; deterministic-squad variant selection no longer consults the removed pressure scope and no longer registers observers. The Revenge-specific cleaner diagnostic snapshot is removed with the option; the generic lobby repairs (registration dedupe, dialog-time cleaner, label pass, Lua 5.0 parse fix) are unchanged.
- Dead prototypes `CoopRevengePolicy.lua` / `CoopRevengeBuilder.lua` moved out of the shipped tree to `coop-ai-audit/prototypes/` (not packaged). Audit trail for the reconstruction: `coop-ai-audit/PRESSURE-REVENGE-REVERSE-SCAN.md` (intent vs achieved logic, gaps R1-R9) and `coop-ai-audit/COOP-ATTACK-PRESSURE-REVENGE-MAP.md` (full connection map of the removed mechanic).
- Content is v71 minus the mechanic: changed entries against the v71 baseline are exactly the 12 files pinned in `coop-ai-audit/tests/test_v72_archive.py`; removed entries are `lua/CoopAttackPressure.lua`, `lua/CoopRevengePolicy.lua`, `lua/CoopRevengeBuilder.lua`. No in-game confirmation yet: after installing v72 the dialog must show the two pressure/revenge options gone (16 CAIO options, `caio_keys=16/16` in the log), the lobby must open normally, and AI dispatch/production must look stock.
- New UID `campaign_ai_overhaul_72`, version 72. Keep exactly one copy of the mod in `mods`; remove leftover folders from earlier releases.
#RELEASE1.18 (v71)
- Revenge preset path unified (the crooked cut repaired): the preset revenge count used to live in two places - `CAIOResolve` presets stored it in a `Boost` field that `Apply()` parked in a side-channel `ScenarioInfo.CoopAttackPressureBoost` read by a `Boost()` nobody called, while the live reader in `CoopAttackPressure.lua` kept its own duplicate `REVENGE_PRESET_LIMIT` table. Now the preset field is named `CoopAttackPressureRevenge` and `Apply()` overwrites the lobby option value like every other preset field; `Boost()` reads that option (single reader), `RevengeLimitForPreset()` delegates to it, and the duplicate table plus the dead side-channel field are gone. Behavior is preserved exactly: Easy 0 / Medium 1 / Hard 2 / Ultrahard 3 under presets, the lobby option (0-10, clamped) under Custom. Tests: `test_options_archive` ResolveTests pin the overwritten option (and the field's absence), `test_revenge_dispatch` now loads the real `CAIOResolve` through an engine-like import stub so the enqueue path exercises the unified reader.
- Content is v70 plus this unification: changed entries against the v70 baseline are exactly `Changelog.md`, `mod_info.lua`, `lua/CAIOResolve.lua` and `lua/CoopAttackPressure.lua`. No in-game confirmation yet: after installing v71 the preset matrix must behave as before (Custom uses the dialog value, presets override it) and Revenge must still appear exactly once in the dialog (v70 label pass rides along unchanged).
- New UID `campaign_ai_overhaul_71`, version 71. Keep exactly one copy of the mod in `mods`; remove leftover folders from earlier releases.
#RELEASE1.17 (v70)
- Duplicate Revenge rows, second mechanism: owner log `28349970` on v69 shows the lobby opening again (the parse fix works) with a clean registration (`[CAIO_LOBBY] registered: caio_keys=18/18`) - and seven Revenge rows in the dialog anyway, six of them blank (70x `StringFormat (string expected, got nil)` in mapselect `SetTextLine`, i.e. `LOCF` over textless `values`). Key-based dedupe structurally cannot see these rows: they carry our label under FOREIGN keys, appended by a later collector chunk after our registration (the one-shot normalization ran clean, and no `dialog-time normalized` line appeared because nothing matched by key). `dedupeStockOpts` gains a label pass: a row with one of our canonical labels, a non-canonical key and an unrenderable shape (`rowValuesUsable == false`) is removed both at registration and at every dialog redraw; a usable foreign row is untouched. Removed copies surface as `label_dup_removed=N` in the existing audit lines.
- Diagnostics so the next log is conclusive instead of silent: the mapselect-cleaner installer now logs its outcome (`mapselect cleaner installed`, or `NOT installed` with the reason - import failure / missing `RefreshOptions` - instead of a swallowed `pcall`); the first dialog redraw logs one bounded snapshot (`dialog-time first pass: rows=N, revenge_label_keys=...` - the actual keys sitting under our Revenge label, which identifies the polluter's row shape); a dedupe error is logged once rather than swallowed.
- Content is v69 plus this single-file change: changed entries against the v69 baseline are exactly `Changelog.md`, `mod_info.lua` and `lua/AI/LobbyOptions/LobbyOptions.lua`. No in-game confirmation yet: after installing v70 the log must show `mapselect cleaner installed` and `dialog-time first pass`, Revenge must appear exactly once with a non-empty value (foreign copies removed as `label_dup_removed>0`), and the mapselect `StringFormat` warnings must be gone.
- New UID `campaign_ai_overhaul_70`, version 70. Keep exactly one copy of the mod in `mods`; remove leftover folders from earlier releases.
#RELEASE1.16 (v69)
- Lobby black-screen fix: the v67 dialog-time cleaner wrapped the stock map-select `RefreshOptions` as `function(...) return stockRefreshOptions(...) end`. Lua 5.0 (the engine's dialect) allows `...` only in a parameter list - a bare `...` expression is a PARSE error, so the whole `LobbyOptions.lua` chunk failed to load before any `pcall` guard could run: `AIOpts` was never assigned, and the stock collector (`ImportModAIOptions`, called unguarded while `lobby.lua` loads) died iterating our nil list - black screen instead of a lobby. This is also why the v67/v68 cleaner never cleaned anything in game. The wrapper now forwards the stock signature explicitly - `function(skipRefresh) ... return stockRefreshOptions(skipRefresh) end` - no varargs involved. Proven offline three ways: a stock Lua 5.0 parser now accepts all 70 shipped files (before: 69/70, failing exactly at `LobbyOptions.lua:701`); `test_lua50_compat.py` gains a permanent static ban on bare-`...` expressions (plus the optional real-5.0 parse gate); the behavioral lobby tests still pass. The earlier offline harness could not catch this: lupa runs Lua 5.1+/5.5 grammar, where `f(...)` is legal - in-game confirmation is still required (see below).
- Content is v68 plus this single-file fix: changed entries against the v68 baseline are exactly `Changelog.md`, `mod_info.lua` and `lua/AI/LobbyOptions/LobbyOptions.lua`. The v67/v68 archives contain the parse defect - replace the mod folder, do not patch in place. No in-game confirmation yet: after installing v69 the FAF lobby must open normally, the client log must show `[CAIO_LOBBY] registered: caio_keys=18/18` (and a `dialog-time normalized stock list` line if a later mod pollutes the list), `CAIO:OPT Revenge batches per lost attack squad` must appear exactly once with a non-empty value, and AI bases must produce units (the v68 CoopRandom fix rides along unchanged).
- New UID `campaign_ai_overhaul_69`, version 69. Keep exactly one copy of the mod in `mods`; remove leftover folders from earlier releases.
#RELEASE1.15 (v68)
- AI bases idle fix: `lua/CoopRandom.lua` exported its API as a purely local table (`local CoopRandom = {}` + `return CoopRandom`). The engine's `import()` returns the module environment and discards the chunk's return value (PSG E-2), so every `CoopRandom.Int`/`OfArray` call resolved to a missing global: the first pick inside each AI brain's `PlatoonBuildManagerThread` raised `access to nonexistent global variable "OfArray"` (logs `28349583`/`28349901`, `campaign-ai.lua(2445)`) and killed the thread - no base produced units while the rest of the mod stayed loaded, hence "AI off, behavior broken". All other CAO modules already export module-environment globals; CoopRandom was the only one on the invisible pattern. It now defines `Int`/`OfArray`/`Report`/`Debug` as environment globals - same API, no caller changes at the five call sites. Two companion defects in the same module fixed with it: `SafeTick`'s `rawget(getfenv(), 'GetGameTick')` could never see the `_G` global (rawget bypasses `__index`), so the draw counter never reset per tick (now falls back to `rawget(_G, ...)`; counter only, RNG sequence untouched); `OfArray` counts via `ipairs` instead of `table.getn`, whose remembered length goes stale after insert/remove under LuaPlus (E-47).
- Tests: T8 (`test_z6_coop_random.py`) now loads the module the way the engine does (fresh environment via `loadstring`+`setfenv`, chunk return discarded) - the old execute-in-`_G` harness consumed the returned table and structurally could not catch this defect - plus an explicit environment-export regression pin. `nondet_scan` gains one justified allowlist entry for the v67 `LobbyOptions.lua` mapselect import (that file runs only in the lobby UI VM; UI->UI, not a sim bridge): 0 findings, 22 allowlisted.
- Content is v67 plus this single-file fix: changed entries against the v67 baseline are exactly `Changelog.md`, `mod_info.lua` and `lua/CoopRandom.lua`. No in-game confirmation yet: after installing v68 the log must contain NO `OfArray` errors, and AI bases must actually produce units (watch factory output / `[PSG_` activity on a campaign map).
- New UID `campaign_ai_overhaul_68`, version 68. Keep exactly one copy of the mod in `mods`; remove leftover folders from earlier releases.
#RELEASE1.14 (v67)
- Dialog-time re-clean for pollution applied AFTER registration. Owner log `28349901` on v66: registration clean (`[CAIO_LOBBY] registered: caio_keys=18/18`, no `normalized` line) yet the map dialog still showed seven blank Revenge rows. The stock collector executes every mod's `LobbyOptions.lua` in `AllMods()` map order, and a chunk running after ours appends rows to the shared stock list directly, bypassing the collector's own key dedup; the one-shot layer-A normalization cannot see rows added afterwards, and the layer-B UI hooks do not mount for a game mod. `LobbyOptions.lua` now installs the same normalization on the map-select dialog's `RefreshOptions` entry from the lobby UI VM (this chunk always executes there): every redraw first re-normalizes the stock lists (dedupe + repair) before the stock body builds its rows, and logs `dialog-time normalized stock list: ...` when it cleans something. Fully `pcall`-guarded; a missing/frozen mapselect module leaves the dialog untouched. The lobby panel benefits indirectly - the shared list is cleaned in place at the first map-dialog redraw.
- Session-marker reads now use `rawget` on the globals table instead of a bare `ScenarioInfo` access, which raised (and dumped a full thread trace into the log) on every import under strict-global builds. Behaviour unchanged.
- Content is v66 plus this single-file change: changed entries against the v66 baseline are exactly `Changelog.md`, `mod_info.lua` and `lua/AI/LobbyOptions/LobbyOptions.lua`. No in-game confirmation yet: after installing v67 the log must show `[CAIO_LOBBY] registered: caio_keys=18/18`, `CAIO:OPT Revenge batches per lost attack squad` must appear exactly once with a non-empty value in the options dialog, and any post-registration pollution must surface as a `dialog-time normalized stock list` line.
- New UID `campaign_ai_overhaul_67`, version 67. Keep exactly one copy of the mod in `mods`; remove leftover folders from earlier releases.
#RELEASE1.13 (v66)
- Lobby-options repair for foreign rows planted under CAIO keys before this file runs. The stock collector (`ImportModAIOptions`, client `f643861`) imports `lua/AI/LobbyOptions/lobbyoptions.lua` from EVERY mod on disk (`AllMods()`, map order, selected or not), so another mod's chunk can leave a row under a CAIO key in the stock `AIOpts` list first - bare key only, textless `values` entries, or a `default` the dialog cannot resolve. v63-v65 dedupe kept the first row per key blind and deleted the canonical copy as a duplicate, so the dialog rendered a blank row whose combo opened on nothing (owner report on v65: duplicate rows with empty values and a single black strip; game log `28349583` shows the clean layer-A case `caio_keys=18/18` with the UI hooks not mounted). Proven by source simulation of the collector flow plus offline tests; the contaminating mod on the owner's disk is not identified (prime suspects are vault-only mods whose LobbyOptions files cannot be read from this repo).
- Layer A (`lua/AI/LobbyOptions/LobbyOptions.lua`): for CAIO-owned keys a later usable row now wins the slot over an unusable first row, and a surviving unusable row is repaired in place from the canonical definition (`values`/`default`, plus `label`/`help` when missing). Usable foreign rows are never rewritten; the v60 fail-safe contract (valid `AIOpts` first, every foreign write under `pcall`, full-list fallback, layer B unchanged) is preserved. The audit line gains `invalid_first_replaced=N, values_repaired=N`, so an incident log shows whether pollution was present before registration; pollution applied AFTER this file ran cannot be intercepted from layer A.
- Content is v65 plus this single-file repair: changed entries against the v65 baseline are exactly `Changelog.md`, `mod_info.lua` and `lua/AI/LobbyOptions/LobbyOptions.lua`. No in-game confirmation yet: after installing v66 the log must show `[CAIO_LOBBY] registered: caio_keys=18/18`, and `CAIO:OPT Revenge batches per lost attack squad` must appear exactly once with a non-empty value in the options dialog.
- New UID `campaign_ai_overhaul_66`, version 66. Keep exactly one copy of the mod in `mods`; remove leftover folders from earlier releases.
#RELEASE1.12 (v65)
- The desync-fix package for co-op determinism (TZ zones Z0 + Z6 core; the per-zone work is tracked in `coop-ai-audit/DESYNC-ZONES-REPORT.md`). The mod resolved its own copy from the engine `__active_mods` array by "first match wins"; the array order differs between clients, so with two installed copies of the mod (a leftover folder plus a fresh install) peers could resolve different copies - a desync precondition independent of gameplay logic.
- Z0: all 21 first-match loops across 18 shipped files now call one verbatim `ResolveSelfMod` helper: the highest NUMERIC version wins (the `version` field, else the uid tail; `_9 < _50` and `_99 < _126` numerically, not lexically), exact ties break by uid string, exactly one bounded WARN (`Coop AI: N copies of the mod are enabled; using ...`) when more than one copy is enabled, and nil when the mod is absent. `campaign-ai.lua` also degrades gracefully when its diagnostics module fails to load (bounded WARN + early return instead of a hard assert). With exactly one installed copy the resolved location is the same as before - no gameplay logic changed.
- Z6 core: new `lua/CoopRandom.lua` - the single entry point to the engine's synchronized Random stream: `Int`/`OfArray` (array input only, never `pairs`), a per-tick draw counter, and `Report` (one `[COOP_RNG] tick=... army=... draws=N` line per call when `CoopRandom.Debug=true`; the flag ships OFF). Replaced call sites: the plan rolls in `aiarchetype-balanced.lua`, `RandomNumber` in `MiscBuildConditions.lua`, the PBM builder pick in `campaign-ai.lua`, and the conditional-build name pick in `BaseManagerPlatoonThreads.lua` (inside its existing `type == 'table'` branch); the unused `ScenarioPlatoonAI.lua` alias is removed. The scouting-path RNG (`BaseManagerPlatoonThreads` :1544/:1572) intentionally ships unchanged - reducing it is a separate change that must be verified in game first (TZ Z6a/Z6b). `CoopRandom.Report` ships WITHOUT call sites: CAO has no per-tick AI-brain point (the only `WaitTicks(1)` sits inside the 10 s PBM loop), so wiring it is a separate owner decision and the one-`[COOP_RNG]`-line-per-tick criterion is not met by this package yet.
- `ProjectRoom`/`AvailableAtHome` (bonus-factory limits) ship unchanged: both are deterministic fail-closed limits, and they are only exported for the regression tests. Offline tests: `coop-ai-audit/tests/test_desync_z0_selfmod.py` (11), `test_z6_coop_random.py` (6), `test_z5_deterministic_limits.py` (7), `test_nondet_scan.py` (4), and `test_v65_archive.py` freezes the archive. No in-game run has been performed for the desync package: per the TZ the check is two clients, 15+ minutes, no `Inconsistent mod order lists`, no unexpected `copies of the mod are enabled` WARN, and identical Random()-dependent behaviour.
- New UID `campaign_ai_overhaul_65`, version 65. Keep exactly one copy of the mod in `mods`; remove leftover folders from earlier releases. If an old copy is still present, the log shows exactly one WARN naming the copy that is used.
#RELEASE1.11 (v64)
- Source-level correction of the lobby/map-dialog duplicate-option bug, built from the verified engine analysis of `lobby.lua` / `mapselect.lua` / `lobbyOptions.lua` (FAF `f643861`). Proven at source: neither renderer dedups what it draws - `RefreshOptionDisplayData` (lobby.lua:4808-4822) merges `globalOpts` + `teamOptions` + `AIOpts` + `scenarioInfo.options` without key dedup, and `RefreshOptions` (mapselect.lua:747-792) rebuilds the map dialog's `Options` from `OptionSource[1..4]` (including `lobbyOptions.AIOpts`) without key dedup. Both draw inside the stock body (`CalcVisible` at lobby.lua:4824 / mapselect.lua:790), which is why the v61-v63 normalizations of `module.AIOpts` alone could not remove already-rendered duplicate rows on the owner's screenshots.
- Layer A (`lua/AI/LobbyOptions/LobbyOptions.lua`): the stock-list normalizer no longer ignores non-string keys - identity is any non-nil key, type-prefixed (the string `'1'` and the number `1` stay distinct); a keyless row whose label matches one of our options is now removed as a stray copy (the collectors dedup by key, so such a row can never be matched and only renders as a label-only duplicate with an empty combo). The file now emits bounded audit lines through the existing `LOG` - `[CAIO_LOBBY] normalized stock list: dup_removed=N, keyless_removed=N`, `[CAIO_LOBBY] registered: caio_keys=18/18`, and the fail-safe fallback line - so the registration result is visible in the game log. Fail-safe contract unchanged: valid `AIOpts` before any guard, all foreign writes under `pcall`, full list fallback.
- Layer B (two new thin UI hooks, `hook/lua/ui/dialogs/mapselect.lua` and `hook/lua/ui/lobby/lobby.lua`, appended to the stock scripts by the engine hook system): the drawn lists are deduped at the render gate. In `mapselect` the hook wraps `RefreshOptions` and `SetupOptionsPanel` so every `CalcVisible` redraw dedups `Options` by option key (plus stray keyless copies of our labels) before the stock renderer reads it; in the lobby the hook wraps `RefreshOptionDisplayData`, pre-normalizes the shared source lists (what the stock merger itself does), and dedups `formattedOptions`/`nonDefaultFormattedOptions` by label text around the stock draw. This also covers the map dialog when the lobby panel was never refreshed (`lobby.lua` never calls `RefreshOptions`). Everything under `pcall`, first entry wins, order preserved, no RNG, `gameInfo.GameOptions`/`Prefs` untouched; if the stock globals or controls are missing the hooks degrade to a no-op.
- Tests: `coop-ai-audit/tests/test_lobby_option_registration.py` now covers numeric-key duplicates (with string/number `'1'`/`1` kept distinct), keyless stray copies of our labels removed while foreign keyless rows are kept, first-wins preservation of the Revenge definition, and the new audit lines; `coop-ai-audit/tests/test_ui_hook_dedupe.py` drives both hooks against a structural model of the stock files (draw happens inside the stock body; repeated map hovers; lobby `CalcVisible` gate; error propagation; degraded no-op). `coop-ai-audit/tests/test_v64_archive.py` freezes the archive. No in-game run has been performed yet: after installing v64 the log must show `[CAIO_LOBBY] registered: caio_keys=18/18` (and, if stale duplicates were present, `dup_removed` lines), and each CAIO option - including `CAIO:OPT Revenge batches per lost attack squad` - must appear exactly once with a non-empty value in both the map dialog and the lobby panel.
- New UID `campaign_ai_overhaul_64`, version 64. Keep exactly one copy of the mod in `mods`; remove leftover folders from earlier releases.
#RELEASE1.10 (v63)
- Honest correction to the v61 lobby-duplicate fix: it was idempotent only against ADDING a key. If the stock `AIOpts` list had already been polluted earlier in the same UI session (old mod copies, repeated refreshes or a collector without key dedup), `hasKey`/`allKeysPresent` found the first copy, the file returned an empty list and the dialog kept rendering all 4-7 `CAIO:OPT Revenge batches per lost attack squad` rows. Source-level tests never covered a stock list that already contained duplicates, and there was no owner-side confirmation that the rows disappeared. Reproduced in a Lua stub: v62 leaves 5 Revenge rows in a polluted stock list.
- `LobbyOptions.lua` now normalizes each reachable stock list before deciding anything: `dedupeStockOpts()` removes every later entry whose key was already seen (first entry wins, backwards `table.remove` after a forward marking pass), so stale duplicates are deleted, not merely tolerated. `noDuplicateKeys()` is added to the read-back check: a list that still contains duplicates is no longer accepted as proof of a clean registration, so the fail-safe path is used instead. All normalization runs inside `pcall`; the v60/v61 fail-safe contract (valid `AIOpts` first, every foreign write guarded, full list fallback) is unchanged, Lua 5.0 syntax only.
- Tests: `coop-ai-audit/tests/test_lobby_option_registration.py` now covers the exact screenshot pattern (5 duplicate Revenge rows), both path spellings, 7 rows over repeated copies/refreshes, frozen module tables and first-wins preservation (12 tests). `coop-ai-audit/tests/test_v63_archive.py` freezes the archive. No in-game run has been performed: a fresh owner-side screenshot/log from v63 is still required to confirm each CAIO option appears once.
- New UID `campaign_ai_overhaul_63`, version 63. Keep exactly one copy of the mod in `mods`; remove leftover folders from earlier releases.
#RELEASE1.9 (v62)
- Deterministic native scenario patrol rotation for the category squads. The v54 route copied the stock `DefaultOSBasePatrol` lookup and always chose the first `<Brain>_<Location>_BasePatrolChain` (master/brain fallbacks); native scenario attacks instead use `ScenarioPlatoonAI.PatrolChainPickerThread`, which picks one of the mission's `PatrolChains` with `table.random`. Audit: `coop-ai-audit/ATTACK-MANAGER-RECON.md` (sections 5-8) and `coop-ai-audit/NATIVE-PATROL-ROTATION.md`.
- `CoopDeterministicSquads.lua` now builds one patrol inventory per army+domain from sim-side data only: `Scenario.Chains` (engine-loaded map chains), the AttackManager master specs' `PlatoonData.PatrolChains`/`PatrolChain` (`brain.AttackData.Platoons`, written by `ScenarioUtilities.LoadOSB`) and the stock `DefaultOSBasePatrol` lookup. Names are filtered by domain/route tokens, deduplicated, checked against `Scenario.Chains` (and non-empty marker lists) and sorted by name; a plain counter in `ScenarioInfo.CoopDeterministicSquads[army].chainCursors[domain]` rotates through the sorted pool round-robin. No `Random`, `table.random`, `math.random` or UI state is used for chain selection, so every peer computes the same route.
- The chosen chain is still handed to the stock `ScenarioPlatoonAI.PatrolThread` (`PlatoonData.PatrolChain` -> `ScenarioFramework.PlatoonPatrolRoute`), so orders, formation and contact fighting stay engine-side; `attack_route domain=... chain=...` is logged on success. Land/Air can also use a `<Brain>_<Location>_BasePatrolChain` like stock AM platoons; Sea uses naval attack chains only and never a MAIN-base land route. When no usable chain exists the previous revenge-style fallback is kept (`AttackFormation` plus `AggressiveMoveToLocation` to the nearest enemy structure/unit/ACU). Squad creation, PBM/AM counters, locks, handles, revenge and the variant rotation are untouched; this changes only the route of already-formed deterministic squads.
- New UID `campaign_ai_overhaul_62`, version 62. Tests: `coop-ai-audit/tests/test_deterministic_squads.py` (native inventory, sorted/deduped pools, per-army/domain round-robin, pool growth, no-RNG source gate, `PatrolThread` dispatch, fallback) and `coop-ai-audit/tests/test_v62_archive.py`. Installation note unchanged: keep exactly one copy of the mod in the `mods` folder; remove leftover `Campaign_AI_Overhaul-vXX` folders from earlier releases. Lua 5.0 syntax only; in-game behaviour still needs an owner-side log/screenshot.
#RELEASE1.8 (v61)
- Fix the duplicate `CAIO:OPT Revenge batches per lost attack squad` rows in the lobby options dialog (owner screenshots `coop-ai-audit/evidence/lobby-duplicate-revenge-1.png` and `-2.png`). From v54 to v60 the options file tried to guess whether it had already registered, using session state (global/module markers, `ScenarioInfo`) and then returned either the whole option list or an empty one. Any collector that re-imports the file or appends the returned list to the stock `AIOpts` list without that state being shared adds another set of rows on each pass, which is why the same option stayed duplicated through six releases.
- Registration is now idempotent by data, not by session state: `LobbyOptions.lua` inserts its options into the stock `/lua/ui/lobby/lobbyOptions.lua` (`AIOpts`) list(s) itself, under both path spellings, skipping every key already present, and returns an empty `AIOpts`. The legacy `ImportModAIOptions` then merges nothing, `RefreshOptionDisplayData` re-reads the same stock list on every refresh, and the new custom lobby's `GetLobbyOptions` reads it too (`AppendUniqueByKey` dedups); leftover copies of older mod folders and repeated imports can no longer add duplicates even when the collector itself has no key dedup.
- The v60 fail-safe contract is kept: `AIOpts` is assigned a valid full list first, all probing/merging runs inside `pcall`, every foreign-table write is independently guarded, and the merge is proven by reading the stock list back. If no stock list can be reached or written (frozen/odd module tables), the file falls back to the full list so the lobby can still load (no repeat of the v59 black screen). The session markers remain only as a fallback for VMs with no reachable stock list. Lua 5.0 syntax only.
- New UID `campaign_ai_overhaul_61`, version 61. Installation note unchanged: keep exactly one copy of the mod in the `mods` folder; remove leftover `Campaign_AI_Overhaul-vXX` folders from earlier releases.
#RELEASE1.7 (v60)
- Fix the v59 black-screen regression: the strengthened lobby-options guard wrote marker fields to foreign tables (stock lobbyOptions modules, ScenarioInfo) without protection, so on clients where those writes raise, this file aborted before assigning `AIOpts` and the lobby died while loading its options (black screen at startup). The guard now runs fully fail-safe: `AIOpts` is always assigned a valid list first, every probe/write is pcall-guarded, and any guard error falls back to registering the full option list. New UID `campaign_ai_overhaul_60`, version 60.
#RELEASE1.6 (v59)
- Duplicate lobby option rows (the Revenge option repeated many times) fixed harder. The v54 register-once guard relied on a single marker field on the stock lobbyOptions module; clients import that module under both `lobbyOptions.lua` and `lobbyoptions.lua` spellings and the legacy collector merges into the stock list itself, so the marker alone could be missed. Registration now checks three independent stores before contributing options: whether any CAIO key is already present in a stock lobbyOptions list (either spelling), marker fields on those modules, and global/ScenarioInfo session markers; any hit makes the import contribute an empty list. Keep a single copy of the mod in the mods folder regardless - leftover folders from previous versions are what feeds duplicates to every collector. New UID `campaign_ai_overhaul_59`, version 59.
#RELEASE1.5 (v58)
- One normal trace switch instead of eight debug toggles. `CAIO:DEBUG Trace mode` (Disabled / Sampling / Full, default Disabled) replaces the former per-subsystem options, which mostly required Full log level, depended on the AI-diagnostics toggle, and could flood the game with thread dumps. Sampling enables only the bounded report set - production trace (orders/quotas/factory state, hard per-base budget) and the rotating engineer census - and works at Compact log level. Full adds the deep diagnostics on top: AI diagnostics (incl. the engineer attack trace and order dumps), assist decisions, attack lifecycle, the per-aircraft air trace and transport snapshots. All trace readers now validate callables before invoking them (dead-object and non-callable raises dumped full threads on some engine builds - the v53/v55 lag/crash), traces stay silent when the log level is Disabled, and the old debug option keys are removed (saved lobby presets fall back to trace Disabled). New UID `campaign_ai_overhaul_58`, version 58.
#RELEASE1.4 (v57)
- Air-unit trace no longer lags/freezes the game with traces on (same symptom as the v53 test, reproduced in the v55 log `game_28344434`: ~34k thread-dump lines, crash at t=424). Tracked aircraft that die stay in the trace index, and the engine getters `GetEntityId`/`IsIdleState`/`GetCommandQueue` raise on destroyed units; on this engine build every raised error prints a full thread dump even inside `pcall`, so each dead aircraft re-dumped every beat (`entity=read_error idle=read_error queue=read_error`). The trace now checks `unit.Dead` before any getter, logs a dead unit once as `dead=true` and stops sampling it; traced callables are also type-validated (function, or userdata/table with `__call`) before invocation, and the position result is type-guarded before indexing. The traces remain opt-in Full-log diagnostics with their inherent overhead; the dump flood is gone. New UID `campaign_ai_overhaul_57`, version 57.
#RELEASE1.3 (v56)
- Deterministic squads actually form now. In the v55 log (`game_28344434`, Dawn) the per-army builder registration worked (17 builders for every army), but PBM never ordered a single squad in 424 seconds: the builders carried a fixed MAIN location type, while campaign PBM locations are named per base (`M1_Order_MainBase` etc.), so the location filter skipped the builders at every base before conditions were even checked. The builders now omit `LocationType` (any base; the base whose primary factory can build the template is used, one building squad per builder via its single handle). New UID `campaign_ai_overhaul_56`, version 56.
#RELEASE1.2 (v55)
- Two fixes from game_238023_28344412 (v53, Dawn). (1) Deterministic builders now carry an army suffix (`CoopDeterministic_<Domain>_<Variant>_<Army>`): stock `PBMAddPlatoon` rejects a builder name already present in the plan's shared builder table, and all campaign brains of a mission share one plan, so only the first army registered its squads while every later army logged `register_failed` 17 times and got no deterministic squads at all; registration failures now also log the engine error. (2) The opt-in air-unit trace no longer raises (and dumps a full thread dump per raised error on some engine builds) when sampling objects without the traced method (e.g. buildings have no `GetPlatoon`); the traced callables are pre-checked like the other trace readers, which removes the log flood that froze the game at about t=174 with the trace on. New UID `campaign_ai_overhaul_55`, version 55.
#RELEASE1.1 (v54)
- Lobby options register only once per UI session even when several copies of the mod are installed (duplicate-option fix; keep a single `Campaign_AI_Overhaul` folder in mods). Deterministic Land/Air squads now follow the stock AttackManager scenario patrol route when the mission defines `BasePatrolChain`s (ScenarioPlatoonAI DefaultOSBasePatrol path), with the revenge-style attack-move as fallback; Sea squads unchanged. New UID `campaign_ai_overhaul_54`, version 54.
#RELEASE1.0 (v53)
- Release package on the v52 test-build lineage: revenge-only batches with the sized lobby option and tier randomizer (#REVENGE1.0 below), deterministic category squads, and base reclaim with a transport-assisted seed engineer (#BASERECLAIM1.0 below). New UID `campaign_ai_overhaul_53`, version 53; v52 was a local test build, so remove the old `Campaign_AI_Overhaul` folder before installing. All new sim randomness uses the synchronized engine `Random()` stream (never `math.random`), seed-donor ties break by EntityId, and timing uses sim time only, so co-op peers stay in lockstep. Deterministic squads, base reclaim and the transport delivery have not yet been verified in game.
#BASERECLAIM1.0
- Revive destroyed AI bases. A watcher over each AI brain's BaseManagers now tracks bases that the scenario switched off while razed, or that were razed outright (no factories left in the base area after having had some); intact bases switched off by the scenario are left alone. Enemy armies get their base back after about 3 minutes unconditionally; bases allied to the players wait 10 minutes for an empty base area, and an allied player's building appearing while the revival engineer is travelling cancels the episode and recalls him. Relations are re-evaluated continuously, so mid-mission alliance flips (e.g. Celene in Dawn) change the rules for running episodes. If the dead base has no engineers left, one bonus-pool engineer is borrowed from a healthy base of the same army; trips estimated over about two minutes go by the stock transport pool instead (sized by the engineer's TransportClass, returned to the pool after delivery), shorter ones are walked; the engineer then builds a T1 land factory; the stock BaseManager then restaffs and rebuilds the base itself. New lobby option `CAIO:OPT Revive destroyed AI bases` (default Enabled); transitions are logged as `[COOP_BASE_RECLAIM]`. See `coop-ai-audit/BASE-RECLAIM-SPEC.md`.
#REVENGE1.0
- Revenge batches after a fully lost attack squad are now an explicit, sized setting. New lobby option `CAIO:OPT Revenge batches per lost attack squad` (0-10, default 0) applies under Custom difficulty. Difficulty presets fix the count: Easy 0, Medium 1, Hard 2, Ultrahard 3. The v52 queue implementation (jobs with the loss point as target, AttackFormation + attack-move on formation, 100-per-army cap) had presets Hard 2 / Ultrahard 3 but Medium and Custom hard-zeroed with no lobby control; Medium is now 1 and Custom reads the option, clamped to 0-10. The Medium preset also arms enemy-AI attack pressure (scope `Enemy AI only`, as Hard/Ultrahard); previously it left the scope disabled, so its revenge count could never trigger. A fully lost squad now queues revenge jobs only (no normal replacement batch), each formed from randomly selected ready attack platoons preferring the destroyed squad's tier.
- The loss log line reports `revenge_added=N revenge_reason=ok tier=<tier>`, counting only the revenge batches queued for the loss (there is no normal replacement batch any more; v52 queued one normal per loss).
- Scope is unchanged: the count only matters while extra attack batches are enabled for the army, and each batch is still baseline-sized through the stock AttackManager dispatch. In `game_238023_28344192` (v52 test build, hard-coded 3) the mechanism itself worked end to end: 10 sampled full-cohort losses credited 30 revenge batches, 10 revenge batches formed at full strength, and 24 batches remained queued at game end.
- Deterministic category squads: fixed Land/Air/Sea attack squads defined by unit categories (not blueprint ids) are registered as PlatoonFormBuilders at MAIN bases and become available as soon as a factory of the required tier exists (e.g. after auto-upgrade). Variants rotate in order; Land/Air sizes follow a 10/16/20/24 ladder that resets, every third squad is randomized with 50% probability, and no variant repeats more than three times in a row. Formed squads attack like revenge squads (AttackFormation + attack-move to the nearest enemy structure/unit/commander) and their full loss queues revenge batches like any stock squad. See `coop-ai-audit/DETERMINISTIC-SQUADS-SPEC.md` for the verified category matrix.

#PBMCLEANUP1.0 (v50)
- Fix a real production bug that could block a whole air reaction. `PBMBuildNumFactories` removes template squads whose build quantity came out as zero, and the fork walked the list **forwards** while deleting. Two zero squads standing next to each other therefore left the second one behind (deleting the first shifts the second into an index already passed).
- A leftover row keeps its negative minimum, and `PBMFormPlatoons` flips negative minimums to 1 before calling the native `CanFormPlatoon`. The row becomes `min=1, max=0`, which can never be satisfied, so forming fails every pass and the builder re-orders forever.
- This is exactly the loop recorded in `game_28243021` on the T3 bomber reaction: `order -> can_form=false queued=0` repeating at t=3336.5, 3477.9, 3619.3 with no `formed` and no `dispatch`. Upstream FAF `f643861` already walks backwards here; the fork had diverged.
- The loop now walks backwards, matching upstream. Nothing else changes: same template sizes, same priorities, same `ChildCount`, same quotas.
- Affects every PBM template that can end up with adjacent zero squads, so it is not limited to bombers. The old behaviour is kept as a test so the regression cannot silently return.

#BONUSCAP1.0 (v49)
- A base now has a hard ceiling of **24** bonus factory engineers. The per-factory option limit was never a base ceiling: with limit `I` and `N` registered factories the module staffs up to `N*I`. `game_28251918` ran Ultrahard (`I = 8`) on a base with `N = 8` and reached `members=64` by `t=367`, then stayed at 64 for the remaining 363 seconds - 64 bonus units built and adopted on top of the mission's own 20-engineer quota, with no further benefit.
- The ceiling counts pending reservations as well as live helpers, so the last batch cannot overshoot it, and it is enforced in three places: `CanBuild`, `BuildStarted` and the per-unit `AdoptPlatoon` loop.
- 24 is deliberately generous: three times the Ultrahard per-factory limit, enough for a wide base, and it still lets the base reach the point where both factories are loaded.
- Nothing else changes: same batch sizing, same distribution, same accounting boundaries. Only the runaway `N*I` population is bounded.

#TRACEBUDGET1.0 (v48)
- The production trace no longer runs out of lines mid-game. In `game_28251846` army 5 hit the 320-line per-army cap at `t=387` while the game ran to `t=773`, so four hundred seconds of play had no data at all - including the one measurement the whole exercise exists for, whether the 44 adopted engineers ever build anything. `construction_engineers` was last reported at `t=185`.
- The budget is now per **base** instead of per army, and the cap is 1200 lines. One base can no longer be starved by others, and 1200 lines is roughly ten minutes of the 20-second beat with five lines per base, versus six minutes before.
- A base with no `BaseManager` is reported at most twice and then skipped entirely. In the previous log 195 of 1100 lines were `base=MAIN state=absent` from five AI armies that never build a base; those lines burned the same budget the one real base needed, and they said nothing new after the first one.
- Every line now carries its base name in the header (`army=5 base=M1_Seraph_Base order ...`) instead of repeating `base=` inside the detail, so a line can never be attributed to the wrong base.
- Diagnostics only: same reads, no orders, no writes, no waits. Off by default.

#FACTORYBATCH1.0 (v47)
- Bonus factory engineers are now ordered **one per eligible factory** instead of one at a time. `game_28251332` showed 21 orders between t=104 and t=367, every one of them from the air factory at `T3_Air`, while the land factory sat behind a queue of 7.9 and never received an order. Eight registered factories were being staffed by a single builder issuing a single unit per 10-second PBM pass, so the order rate was the bottleneck, not the engineer quota (which was full at 20/20).
- The order now uses the stock PBM "one per factory" mode: the bonus template sets `min = -1`, and `PBMBuildNumFactories` resolves the size at order time from the factories that can actually build that engineer. A T2/T3 factory counts for a T1 order; a T1 factory never counts for a T3 order. The shared `CreateEngineerPlatoonTemplate` used by ordinary BaseManager engineers is untouched (`min=1, max=5`).
- A batch arrives as N units in one platoon, so `AdoptPlatoon` was rewritten to adopt each engineer individually instead of disbanding anything that is not exactly one unit. Each adopted engineer still gets its own home factory, member slot, death trigger and assistant thread, so the bonus pool stays separate from `CurrentEngineerCount` and `PermanentAssisters` as before.
- Fixed a pile-up bug the batch would otherwise have created: `CountAssigned` counted only registered helpers and ignored the units from the same batch, so every unit of a batch chose the same least-loaded factory. Batch units now see the ones already placed for that order (`CountAssigned(..., batch)`), and no factory can exceed `CoopFactoryEngineerAssist`.
- Order size is bounded by the option limit, so the batch can never request more than the per-factory cap admits.
- No production, quota, priority or timing behaviour changed beyond the order size and its distribution. Everything else is the same code path.

#PRODTRACE1.1 (v46)
- Re-release of the production trace to pick up the `LocationType` fix. PRODTRACE1.0 (v45) as first played in game_28251274 looked up each base by the array index, so `manager` was nil for every base: the quota line printed `missing=manager`, `bonus` printed `state=absent`, and `PBMGetAllFactories` got `1` instead of a base name. All per-base data in that log was lost, not absent in the game. v46 reads the base name from `location.LocationType` and logs `missing=location_type` if it is truly absent.
- No other change: same log level (Compact works), same bounds, same options.

#PRODTRACE1.0 (v45)
- New `CAIO:DEBUG Production trace`, and it is the only diagnostic here that logs at **Compact** (`CAIOLogLevel = 2`), not only at Full. Every earlier trace is Full-only, and the logs actually sent back are Compact, so "was a platoon ordered, did it form, why did the bonus worker never start" could not be answered from them at all.
- Once per base every 20 seconds: engineer quota versus current and building counters, construction-assist state, each engineer builder with its handle slots and live build-conditions result, primary factories per type with their guards, and the bonus-assistant picture (members, loans, examined/started/ended). Every engineer order is logged with its real batch `bp:min:max`, so "one at a time" is directly visible.
- Read-only: no orders, RNG, waits, threads, counters or production changes. Bounded to 320 lines per army and one sample per base per 20 seconds.
- Disabled by default, so nothing changes when the option stays off.
- Fix from game_28251274: the trace printed `base=1 missing=manager` for every army because `PBM.Locations` is an array and the base name is `location.LocationType`, not the array index. All per-base lines (quota, factories, builders) were blank because of it.
- Install folder is `Campaign_AI_Overhaul`, as in every published release since v33. The diagnostic ZIP was briefly named after `Coop_AI_Mod`, which is the **original** mod this fork conflicts with; that name belongs to the historic builds of the original, not to this fork.

#AIRTRACE1.0 (v44)
- New opt-in `CAIO:DEBUG Air unit trace` (key `CoopAirUnitTrace`, off by default, requires CAIO:LOG Full and engineering/platoon diagnostics). It follows individual aircraft: the full expected template at order time, the ArmyPool membership at that moment, then every unit that actually enters the platoon, sampled every 10 simulation seconds with idle state, command queue count, owning platoon, position and age.
- Written for the "idle bombers" question. The previous logs could show that an order existed and that a counter stayed at zero, but never what happened to a specific aircraft. Bounds: 40 orders per army, 40 samples per unit, bounded log lines only.
- Diagnostic reads only: no orders, no state changes, no production or behaviour change. Disabled by default, so gameplay is unchanged when the option stays off.
- Same UID scheme as v43: `campaign_ai_overhaul_44`.

#UIDPERRELEASE1.0 (v43)
- New mod UID: `campaign_ai_overhaul` -> `campaign_ai_overhaul_43`. The vault upload rejects a UID that already exists ("A mod with UID ... already exists"), so the constant UID introduced in v40 made every later upload impossible. The engine documentation is explicit: every version of a mod needs its own `uid`, while the `name` stays identical so the client still recognises it as one mod.
- The version number is therefore back in the UID, but the matching rule in the code is not: all 20 self-lookups now use a prefix check (`uid` that starts with `campaign_ai_overhaul`) instead of an exact comparison, so future releases only change `mod_info.lua` and never touch code again. That was the actual goal of the v40 cleanup and it is kept. The constant `20` is the length of `campaign_ai_overhaul` itself.
- The exact-match guard is gone on purpose: the client can hold several versions of the same mod, and a prefix match finds whichever copy is active.
- Upgrading: v43 is a different UID from v40-v42, so remove the old `Campaign_AI_Overhaul` folder before installing, exactly as in the v39 -> v40 step.
- Game logic inside v43 is byte-identical to v42; only the identifier and the matching rule changed.

#LICENSENOTICE1.0 (v42)
- `LICENSE` now names both copyright holders: Dhomie (2023, original Coop AI Adjustments) and Editor+ (2026, fork changes). It is still one MIT licence text, not a second licence or a licence choice; the original mod's notice is kept because the MIT terms require it to travel with the code.
- The mod description says the same, and `LICENSE` at the repository root is now byte-identical to the shipped one, so the repository banner and the package no longer disagree about who holds the copyright.
- Documentation and metadata only: no Lua file and no game logic changes relative to v41.
- Same UID (`campaign_ai_overhaul`) and same install folder, so v42 replaces v41 in place.

#README1.0 (v41)
- Replaced the shipped `README.md`, which was still the placeholder text of the imported repository ("# FAF-Campaign-Experiments", "used to test changes/fixes"), with a real README for this mod: what it does, an explicit statement that it is an independent fork of Coop AI Adjustments maintained upstream by Dhomie42 (Grandpa Sawyer), where to look inside the package, the licence and credit split, the AI-assistance disclosure, and the installation/compatibility notes.
- Documentation only: no Lua file and no game logic changes relative to v40. In the metadata only `version = 41` moved; the UID, name, description, author and conflicts are untouched.
- Same UID (`campaign_ai_overhaul`) and same install folder, so v41 replaces v40 in place.

#UIDCLEANUP1.0 (v40)
- Mod UID changed from `campaign_ai_overhaul_v34` to `campaign_ai_overhaul`: the version is no longer baked into an identifier, so future releases never have to touch code references again.
- All internal self-lookups through `__active_mods` follow the new UID (17 modules); the install folder `Campaign_AI_Overhaul`, the name and the `version` field are unchanged.
- The old UID remains only where it must: `conflicts = { "coop_ai_mod_v21" }` still names the original mod, and the historical changelog entries keep their text.
- Upgrading from a v39 folder: the client treats the new UID as a different mod, so remove the old `Campaign_AI_Overhaul` copy manually before installing v40, otherwise two AI mods can be enabled side by side.
- Metadata and identifier only: game logic inside v40 is byte-identical to v39.

#VAULTDESC1.0 (v39)
- Mod description rewritten to what the FAF vault rules ask for, without repeating what the mod lacks: it opens with what the mod does, then states the license of the fork (MIT, inherited from Dhomie42's mod, with the hooked FAF/GPG game files kept under their own copyrights), an explicit AI-assistance disclosure ("AI disclosure: this fork was produced with extensive AI assistance" - an AI assistant took part in the analysis, code changes, audit documents and release packaging, while a human maintains the mod and reviews every change), full attribution of contributors and of the original mod, and the compatibility warning last.
- No version, test marker or release counter in the name or the description; the version stays in the `version` field only.
- License wording follows the original author's own statement: Dhomie42 (Grandpa Sawyer) confirmed the Coop AI Adjustments mod is MIT licensed (Discord, 2026-12-09); his builds carry the same `LICENSE` and `copyright = "MIT License"` since v21. The fork does not claim a license over the hooked FAF/GPG game files.
- Metadata part of v39 is the description only; the same archive also carries the #STRUCTUREFACTORYSKIP1.1 gameplay fix, which is the only module that changed relative to v38.

#STRUCTUREFACTORYSKIP1.1 (v39)
- Fixed (game_28250996): the non-factory auto-upgrade pass was latched whenever *any* registered structure of the base was in the `Upgrading` state, including factories. On bases where the stock factory scheduler upgrades factories back to back, every completed pass reported `upgrading=true` and the module ordered nothing for the whole game (4+ minutes of game time with `eligible` candidates present, base gate `ready`).
- Factory upgrades are now excluded when latching the pass: they belong to the stock factory scheduler and are already filtered out as candidates by this module, so they can no longer suppress non-factory orders.
- An observed non-factory upgrade, a pending order of this module and the 30 s spacing between orders keep latching the pass exactly as before.
- Not the cause: mass shortage. In the same log the AI held a full mass storage; the pass was blocked by the latch, not by resources.
- Diagnostics: `[COOP_STRUCTURE_UPGRADE] event=scan upgrading=` now reports only that non-factory latch. Counter vocabulary and the 96-line line budget are unchanged.
- Tests: new probes assert that an upgrading factory no longer blocks a valid mex/structure order and that a non-factory upgrade still does. Whole repository suite passes in this environment.

#CONFLICTWARN1.0 TEST (v38)
- Compatibility warning added: do not enable Campaign AI Overhaul together with the original Coop AI Adjustments by Dhomie42. Simultaneous use of both mods is untested and may cause errors or even prevent the game from starting; use one or the other. Coexistence may be revisited after the original mod updates.
- The warning is in the mod description shown by the mod manager, and the original mod's uid is declared in the `conflicts` metadata field.
- Metadata only: game logic is byte-identical to v37.

#OPTIONS1.0 TEST (v37)
- Rebuilt the lobby options into three families: CAIO:LOG (log output), CAIO:DEBUG (debug subsystems) and CAIO:OPT (real gameplay systems), plus the new master option CAIO Difficulty.
- New CAIO:LOG Game event log level: Compact (default, bounded operational events only) replaces the oversized diagnostic output; Full is an explicit opt-in for troubleshooting; Disabled writes nothing.
- CAIO:DEBUG subsystems (engineering/platoon diagnostics, engineer attack trace, assist diagnostics, attack lifecycle, engineer census, transport diagnostics) are disabled by default and only write at Full log level.
- CAIO:OPT defaults follow the standard: idle factory auto-upgrade enabled, idle non-factory structure auto-upgrade enabled, minimum base engineer staff at least 6, bonus factory engineers 2 per factory.
- CAIO Difficulty (default Custom) overrides those CAIO:OPT behavior settings: Easy (staff 2, no bonus engineers, no upgrades), Medium (staff 4, 1 bonus engineer, non-factory upgrades only), Hard (staff 6, 3 bonus engineers, all upgrades, enemy AI adds one aggressive attack batch after a full loss), Ultrahard (staff 6, 8 bonus engineers, all upgrades, double aggression: two extra batches).
- The attack pressure module now queues its extra batches per the difficulty aggression multiplier; dispatch through the stock AttackManager is unchanged.

#CREDITS1.0 TEST (v36)
- Author shown as MacJoystick; the description now opens with a fork notice naming the original Coop AI Adjustments by Dhomie42 and keeps all existing credits (Dhomie42, power526 (Discord) / MacJoystick (FAF), AI assistance)
- Metadata only: game logic is byte-identical to v35
- Preserve published v30-v35 archives and the Campaign_AI_Overhaul install folder; replace the complete folder for this experimental v36
#UIDCHANGE1.0 TEST (v35)
- New independent UID campaign_ai_overhaul_v34 replaces the inherited coop_ai_mod_v21; the mod no longer shadows or replaces the original Coop AI Adjustments in the lobby and mod manager
- All internal active-mod self lookups follow the new UID; name, description and credits are unchanged
- IMPORTANT: old copies no longer auto-replace each other - remove every previous copy manually (the original Coop AI Adjustments and any old-UID builds) before installing, otherwise two AI mods can be enabled at the same time
- Preserve published v30-v34 archives and the Campaign_AI_Overhaul install folder; replace the complete folder for this experimental v35
#FACTORYUPGRADE1.0 TEST (v34)
- Resolve factory auto-upgrade targets canonically when the stock structure upgrade templates have no chain: the blueprint's own General.UpgradesTo under the shared reverse-metadata, structure and native CanBuild checks
- Covers campaign support factories (for example z*95xx to z*96xx) and any other declared chain the stock templates omit; stock template chains keep precedence and no alternative branch is guessed
- Honor the explicit Disabled factory auto-upgrade choice; one order per base per pass, busy/upgrading/T3 filters, pending grace and bonus guard behavior unchanged
- Add bounded CoopFactoryAutoUpgrade order diagnostics (64 lines, diagnostic modes 2-6) and report the unit blueprint in the stock failsafe upgrade-ID warning; clean error-cap logs stay quiet
- Preserve published v30-v33 archives and the Campaign_AI_Overhaul install folder; same UID, replace the complete folder for this experimental v34
#STRUCTUREUPGRADE1.1 TEST (v33)
- Admit initial named structures through exact maintained BaseManager template membership, even without a preassigned BaseName; no radius/world scans
- Permit canonical upgrades after an exact map FinalUnit is reached; carry an identity/army/name-bound satisfaction witness through completed replacements and consult it in both stock completion callbacks and the failsafe loop
- Preserve map FinalUnit values, outstanding goals, rebuilt units, ownership checks and factory behavior; do not infer goal completion from tech/category
- Bound template/mission/registry traversal to four cursor transitions per step, including empty containers; remove the old global 64-entry mission-table rejection
- Add bounded worker-start/gate/scan-rejection diagnostics; no per-building log flood, no claim of FAF or 4+ player performance validation
- Rename the mod to Campaign AI Overhaul and update English credits: original work by Dhomie42; further development by power526 / MacJoystick with AI assistance
- Preserve published v30/v31/v32 archives; same UID, replace the complete folder for this experimental v33
#STRUCTUREUPGRADE1.0 TEST
- Independent sequential non-factory upgrades of owned named BaseManager structures, using final merged blueprint UpgradesTo, compatible reverse metadata and native CanBuild
- No hardcoded blueprint IDs, new PBM builders, template registration or guessed alternative branches; custom enhancements/script-only upgrades are not auto-discovered
- Preserve explicit mission UpgradeTable entries; private compare-and-swap name migration through the existing common structure replacement registry
- Four named registry slots per step, one own upgrade in flight per base, retry cooldown, deterministic phases and bounded diagnostic/error output
- Preserve BONUSGUARD1.0, factory production/upgrade scheduling, AttackManager and existing objective bridges; FAF/modded-engine/multiplayer validation still required
#BONUSGUARD1.0 TEST
- Optional nearest-X/Z guard loans from the private bonus-helper pool to registered engineers building structures; no path or world scans
- Preserve factory membership while loaned; retain at least one unloaned helper per factory and admit at most two observed guards/pending reservations per project
- One budgeted selection worker per base, four member slots per step, deterministic ties and staggered helper maintenance; only existing helper threads issue commands
- Do not disband accepted bonus helpers into normal staff when quota drops, a factory disappears, the base pauses or bonus production is disabled; hold privately and retry
- Normal production priorities, singleton engineer orders, AttackManager and v30 objective replacement tracking unchanged
#OBJECTIVETRACKING1.1 TEST
- Separate a common physical replacement registry from objective-specific semantics; adapters register observers without map, faction or blueprint allowlists
- Move lifecycle interception to the general FactoryUnit/StructureUnit UpgradingState; legitimate inherited delegates can omit the order argument
- Preserve explicit unit-pair, same-army, completed/alive checks; isolate adapter failures and reject duplicate transitions
- Remove the v29 shared Unit.OnStopBuild bridge and restore the original campaign-cheat hook unchanged
- Add bounded lifecycle rejection/notification diagnostics and individual original target IDs; upgrades remain enabled
- No claim of automatic support for arbitrary custom mission closures or replacement states that bypass the common hooks; the registry exposes an explicit adapter API
#OBJECTIVETRACKING1.0 TEST
- Preserve logical structure targets for stock SimObjectives.Kill / KillOrCapture through completed upgrades; no synthetic kill and no category-based target expansion
- Guard per-target callbacks against duplicate death/reclaim/capture and stale old objects; retain stock counters, given semantics and target tags/UI markers
- Shared Unit.OnStopBuild bridge handles factory and structure upgrades before old Destroy; cancelled upgrades are not migrated; original campaign cheat OnCreate hook is preserved
- Auto-upgrade enabled in lobby by default; legacy positive bonus settings work without the new option; explicit Disabled remains honored
- Added bounded per-objective registration/upgrade/terminal-event evidence; custom objective implementations and native NotifyUpgrade require in-game validation
#OBJECTIVESAFETY1.0 TEST
- Imported only the bonus-engineer integration from the 5657294 test archive into this older source baseline; no AttackManager/attack-pressure or diagnostic-menu changes
- Split bonus engineers and idle factory auto-upgrade into independent lobby options; auto-upgrade defaults off, including absent/legacy options
- Kept the BaseManager method lookup fix; checked refused upgrade requests before recording pending state
- No synthetic death events or callback copying; scripted mission-requested upgrades are unchanged and may still need mission-specific fixes
- This is containment, not universal objective tracking migration; FAF gameplay has not been tested

#v21 (16.08.2025)
- Temporary fix to the UI announcement system breaking the game which was caused by a recent FAF patch
- Probably other misc. changes

#v20 (23.03.2025)
- Fixed BaseManager producing excessive amounts of Engineers in some cases
- Implemented full BaseManager support for custom Support ACU counts, however all share the same single enhancement specifications per base
- Various code overhauls to support the above feature, ACUs and sACUs use their own platoon thread
- Initial iteration of updated UI and Sim code to improve the Campaign UI ping buttons *(lua\SimPingGroup.lua, lua\ui\game\objectives2.lua, lua\UserSync.lua)*
- For the list of improvements, see the documentation in *lua\SimPingGroup.lua*

#v19 (29.12.2024)
- Fixed BaseManager engineering units sitting idle if they move out of their bases' radius, they will only assist applicable units inside their bases.
- Further fixes, misc. adjustments.

#v18 (22.06.2024)
- Initial code rewrites for campaign-ai.lua, for the purposes of optimization, and easier usage
- Fixed an issue for ConditionalBuilds where FormCallbacks didn't execute if the main platoon thread reassigns the unit. FormCallbacks are now executed before the main platoon thread is.
- Improved the default scouting feature for the BaseManager, scouting platoons will consist as many units as many factories are capable of building them, and they will spread out proper.
- Fixed BaseManager Engineers assisting external factory units, they will ignore them from now on.
- Further fixes, misc. adjustments.

#v17 (28.04.2024)
- Fixed the build loop causing the game simulation to freeze (missing WaitTick inside the loop)

#v16 (27.04.2024)
- Further implementation of build callbacks for structure upgrades, now triggered by Engineers when they start building.
- Changed the original BM upgrade thread into a fallback thread incase the above fails somehow.
- Further fixes, misc. adjustments.

# v15 (20.04.2024)
- Implemented unit build callbacks for OpAI ConditionalBuilds.
- Further tuning of unit build callback usage for the BaseManager in general.
- Fixed T2 units being ignored by TMLs.
- Misc, changes, and fixes.

# v14 (16.12.2023)
- Fixed a crash caused by using AI cheats.
- Potential fix for some transport functionality, like wrong distribution of units, and in some SC1 maps, no rebuilding of transports in rare cases.

# v13 (23.09.2023)
- Reverted the OpAI overhaul, it causes too many issues with existing missions, instead a new individual file might be used for new custom/reworked missions.
- Misc. changes, and fixes.

# v12 (03.09.2023)
- Added a **testing** version for the OpAI overhaul, see BaseOpAI.lua

# v11 (30.08.2023)
- Fixed (hopefully for the last time) the BaseManager's structure upgrade method, it's using unit build callbacks now.
- Recoded the BaseManager's Engineer build function thread via unit build callbacks as well, they'll pick new structures to build faster once their current structure is finished, added a lobby option to set the delay for it.
- Misc code cleanups, probably.

# v10 (04.08.2023)
- Code cleanups in preparation for the upcoming FAF patch, some of the mod's changes are included in the patch.
- Attempt at fixing the BaseManager's structure upgrade method.

# v9 (04.08.2023)
- Code cleanups, adjustments.
- Added FormCallbacks for OpAI ConditionalBuilds.
- Other misc stuff I guess.

# v8 (16.07.2023)
- Fixed non-reworked SC1 campaign maps' AIs building infinite amount of transports
- Slightly adjusted the amount of units the AIs need to form platoons for non-reworked SC1 campaign maps.
- Further cleaned up the files found in the lua/AI/OpAI folder that were used by non-reworked SC1 campaign maps.
- Misc. changes, code cleanups.

# v7 (14.07.2023)
- Added an option to allow AIs to use T3 Strategic Missile Launcher structures. This can mess with SMLs that are controlled via map script, so enable it at your own risk!
- BaseManager now assigns TMLs and SMLs into new platoons, allowing it to use any number inside the base's radius.
- Added AI functionality for SMLs, which can be enabled/disabled any time via the corresponding BaseManager funcionality
- Cleaned up the files found in the lua/AI/OpAI folder that were used by non-reworked SC1 campaign maps.
- Fixed non-reworked SC1 campaign maps' AIs not working properly (caused by some platoon AI function rewrites)
- Misc. changes, code cleanups, bug fixes.

# v6 (09.07.2023)
- Added economy, and build power cheat options for AIs, they are applied to all AI armies, including allied ones.
- Cleaned up the most commonly used *save.lua* files found in the lua/AI/OpAI folder, they contained a lot of duplicate data that weren't even used.

# v5 (04.07.2023)
- Fixed the BaseManager messing up ACU upgrades, for real this time
- Fixed the BaseManager not considering its Engineers as dead if they were either reclaimed or captured.
- AttackManager and PBM now cache their formed platoons' origin base.
- With that, AIs should now only use transports to pick up land platoons units if their origin bases match.
- Added the option to create unique transport platoons, and land platoons to pick unique transport platoons as well, just specify the 'BaseName' in PlatoonData
- Added default transport platoons to the BaseManager, courtesy of 4z0t for the idea, and execution.
- Added new build conditions for the above, also added build conditions to check the unit count of specific platoons.
- Misc. changes, code cleanups.

# v4 (29.06.2023)
- Code cleanups, leftover removals

# v3 (29.06.2023)
- Fixed the BaseManager messing up ACU upgrades that have prerequisites
- AttackManager.lua has been documented  to explain its purpose for campaign

# v2 (06.2023)
- Rewrote most commonly used build conditions, however this is pending a review
- Slightly altered logic how the AI forms random air platoons, it can now pick up to 3 times a single unit type
- AI will build/rebuild structures from their lowest available tech level, freeing up engineers faster
- AI will upgrade its structures more reliably, especially its factories
- AI will self-destruct any leftover units from transport attacks that didn't get loaded in time.

# v1 (06.2023)
- Initial tests with forming platoons
- Added missing child type for the UEF 'Spreadhead' T3 MML
