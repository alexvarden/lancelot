# 0015 — Sim assets are committed, downsized, with their licences

Status: accepted
Date: 2026-12-21
Plan: docs/plans/0016-representative-sim.md

## Context

Plan 0016 gives the sim furniture, people, a dog and textures from free-licence (CC0) sources.
The repo's gate refuses files over 500 KB. The sim must work from a clean checkout, and CI should
build the same world that `make sim` shows.

## Decision

Assets live in `packages/sim/src/lancelot_sim/assets/`, committed. Each is downsized to fit the
limit (textures at most 512 px, meshes decimated). `assets/LICENCES.md` lists every file with its
source page, licence and what was done to it. Only CC0 assets, unless Alex agrees otherwise for a
named file. Each download is approved by Alex first.

Alex, 2026-12-21: "2) a".

## Alternatives

- A fetch script with pinned URLs and checksums, assets git-ignored: a smaller repo, but a clean
  checkout needs the network, and upstream files can move or vanish.
- Git LFS: another tool to install, for a few megabytes.

## Consequences

The repo grows by a few megabytes. Detail is limited by the 500 KB cap, which suits a 15 cm-high
camera at 640 px wide anyway.
