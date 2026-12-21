# 0008 — uPlot for the history charts

Status: accepted
Date: 2026-12-21
Plan: docs/plans/0009-telemetry-history.md

## Context

The history page draws up to 10 minutes at 10 Hz (6,000 points per channel) across several synced
charts, updating every second, on a Mac or a tablet. It must follow the design tokens in both
themes.

## Decision

uPlot 1.6: about 50 KB, canvas, built for time series, with cursor sync across charts. A small
Preact wrapper (`history/Chart.tsx`) reads colours from the tokens and redraws on theme change.

## Alternatives

Chart.js (larger, slower at thousands of points, more config for synced cursors). Hand-written SVG
(simplest to theme, but slow at 6,000 points per series, and we'd rebuild axes and cursors).
Recharts or ECharts (much larger, React-first or heavy).

## Consequences

Canvas can't use CSS variables directly, so colours are read from computed styles and charts
rebuild when the theme changes. One axis per unit within a group (fps and kbit/s) is handled in the
wrapper.
