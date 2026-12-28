# Campaign AI Overhaul

A mod for Forged Alliance Forever's co-op campaign mode. It changes how the campaign
AI runs its bases, engineers and attacks: engineers are matched to each base's needs,
platoons are more aggressive, and the base AI reacts faster.

## This is a fork

This is an independent fork of **Coop AI Adjustments**. The original mod is maintained
upstream by **Dhomie42 (Grandpa Sawyer)**; this fork does not replace it and is not
affiliated with it beyond the shared code history. Do not enable both at once - the
mod metadata declares that conflict.

## Where to look

- `Changelog.md` - what changed in each release.
- The mod manager description - what the mod does, licence, credits, compatibility.
- In game: the lobby options `CAIO:LOG`, `CAIO:DEBUG`, `CAIO:OPT` and the `CAIO
  Difficulty` master option control logging, debug output and AI behaviour.

## Licence and credits

- Original mod and most of the design: Dhomie42 (Grandpa Sawyer).
- Fork development: power526 (Discord) / MacJoystick (FAF).
- The fork's own code is under the MIT License; see `LICENSE`. That file is the text
  inherited from the original mod with two copyright holders: Dhomie (2023, original)
  and Editor+ (2026, fork changes). It is one licence, not two.
- The game files this mod hooks are **not** relicensed by the fork. 23 of them keep
  their original "Copyright (c) 2005/2006 Gas Powered Games, Inc. All rights
  reserved." headers and stay under those terms.
- AI disclosure: this fork was produced with extensive AI assistance. An AI coding
  assistant took part in the analysis, the code changes, the audit documents and the
  release packaging, while a human maintains the mod and reviews every change.

## Installation and compatibility

- Every player in a co-op session must run the same version of the mod.
- Do not run this mod together with the original Coop AI Adjustments.
- Updating: remove the old install folder first. Every release carries a new UID (the
  vault rejects a UID that was already used), so the client treats the old and the new
  copy as two different mods.
