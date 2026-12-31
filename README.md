# Campaign AI Overhaul

Fork of **Coop AI Adjustments v21** by **Dhomie42 (Grandpa Sawyer)**. Many thanks to the
original author. The original mod is maintained upstream by Dhomie42; this repository is an
independent fork and does not replace it.

The mod improves how the campaign AI in FAF co-op runs its bases, engineers and attacks: it
matches engineers to each base's needs, makes platoons more aggressive and makes the base AI
react faster. It is renamed and re-UID'd so it can be uploaded to the FAF Vault as its own
entry, separate from the original.

This repository holds **two different things**, and they should not be confused:

| Path | What it is |
| --- | --- |
| [`Campaign_AI_Overhaul/`](Campaign_AI_Overhaul) | The mod itself - exactly what goes into the ZIP: `mod_info.lua`, `Changelog.md`, `LICENSE`, `README.md`, `lua/`, `hook/` |
| [`coop-ai-audit/`](coop-ai-audit) | Documentation, evidence and tests: log analyses, per-release notes, archive manifests, 70 test files. Not shipped with the mod |
| [`downloads/`](downloads) | Published builds `Campaign_AI_Overhaul-v33.zip` ... `v65.zip`, byte-frozen, plus `Campaign_AI_Overhaul-*-test.zip` diagnostic builds that are never published (`Coop_AI_Mod-*-test.zip` are historic builds of the original mod, not this fork) |

Start with [`coop-ai-audit/README.md`](coop-ai-audit/README.md) - it is the map of the audit
side. For the current build see
[`coop-ai-audit/LOBBY-DUPLICATES-FIX.md`](coop-ai-audit/LOBBY-DUPLICATES-FIX.md) (v64: the
duplicate option rows are fixed at both layers - the source lists are normalized in
`LobbyOptions.lua` and two new thin UI hooks dedup what the map dialog and the lobby panel
actually draw; v61 fix + v63 correction + source-level v64 rebuild). The v62 deterministic
native patrol rotation is documented in
[`coop-ai-audit/NATIVE-PATROL-ROTATION.md`](coop-ai-audit/NATIVE-PATROL-ROTATION.md).
The vault needs a fresh UID per upload, so now
`uid = "campaign_ai_overhaul_65"`, `version = 65`, while the code matches the mod by UID
prefix and needs no edit per release.

## Install

1. Download the ZIP from [`downloads/`](downloads) or from the releases of this repository.
2. Unpack `Campaign_AI_Overhaul/` into the FAF `mods/` folder.
3. **Remove the old install folder first** - every release carries a new UID (the vault rejects
   a reused one), so the client treats the old and the new copy as two different mods.
4. Every player in a co-op session must run the same version.
5. Do not enable this mod together with the original Coop AI Adjustments.

## Licence and credits

- Original mod and most of the design: Dhomie42 (Grandpa Sawyer).
- Fork development: power526 (Discord) / MacJoystick (FAF).
- The fork's own code is MIT licensed, see [`LICENSE`](LICENSE) (identical to
  [`Campaign_AI_Overhaul/LICENSE`](Campaign_AI_Overhaul/LICENSE)): one licence text with two copyright
  holders - Dhomie (2023, original mod) and Editor+ (2026, fork changes).
  The game files the mod hooks are **not** relicensed: 23 of them keep their original
  "Gas Powered Games, Inc. All rights reserved." headers.
- AI disclosure: this fork was produced with extensive AI assistance - an AI coding assistant
  took part in the analysis, code changes, audit documents and release packaging, while a
  human maintains the mod and reviews every change.

---

Далее на русском:

Мод от Dhomie42, который был приведён в более работоспособный лад, с добавлением новых
механик, завязанных на поведении ИИ в Кампании. Функционал описан в настройках лобби и в
описании мода. Создано/отредактировано с использованием ИИ или ИИ-инструментов.
