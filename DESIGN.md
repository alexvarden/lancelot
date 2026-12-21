# Lancelot — design (look and feel)

Decided with Alex on 2026-12-21 (plan 0005 interview). Tokens live in `apps/web/src/tokens.css`
and nowhere else.

## Character: instrument panel

Calm and technical, like a flight instrument. The video is the hero; everything else is quiet until
it matters. Alex: "Instrument panel".

- **Dark first, light as an equal.** Follows `prefers-color-scheme`; an explicit choice is
  remembered per browser.
- **One signal colour** (teal) for "active / you have control / ok". **Red only for stop and
  danger** (e-stop, under-voltage now, link lost). **Amber** for warnings (dipped since boot,
  read-only, video reconnecting). Nothing else is coloured.
- **Numbers are monospace and tabular** so they don't jitter as they change.
- **Motion is functional only:** the joystick knob follows the thumb and springs back; status
  changes cross-fade in 120 ms. No decorative animation. `prefers-reduced-motion` turns even
  those off.

## Layout: dashboard, phone first

Alex chose the dashboard layout and phone first. They pull against each other at 390 px, so:

| Width | Layout |
|---|---|
| Phone (< 768 px) | Video on top (16:9, full width). Under it: joystick (left) and tilt (right), each sized for a thumb. A one-line status strip (link, power, temperature, lease) that opens into the full telemetry panel as a sheet. E-stop fixed top-right over the video. |
| Tablet / desktop (≥ 768 px) | Dashboard: video top-left, drive + tilt under it, telemetry and events panel on the right. E-stop stays top-right. |

16 px gutter on phones. The page never scrolls sideways.

## Controls

- **Drive: virtual joystick.** Drag a thumb stick; release springs back to centre, which stops.
  Up/down is forward/back, left/right is turn. WASD/arrow keys on desktop. Commands repeat while
  held, well inside the 300 ms deadman.
- **Tilt:** a vertical slider, "up" always up (inverted servos are handled from the inventory).
- **E-stop:** always visible, largest red target on the screen, one tap. Cleared by a deliberate
  second action.
- **Control lease:** a clear "Take control" button; when someone else has it, controls are visibly
  disabled with a reason.

## Type

System UI font for text; `ui-monospace` for numbers and readouts. Base 16 px on phones.

## Palette (tokens; values in `tokens.css`)

| Token | Use |
|---|---|
| `--bg` / `--surface` / `--surface-raised` | page, panels, controls |
| `--text` / `--text-muted` | primary and secondary text |
| `--border` | hairlines between panels |
| `--signal` | active, ok, you have control |
| `--warn` | warnings |
| `--danger` | e-stop, link lost, under-voltage now |
| `--focus` | keyboard focus ring |

## History page (plan 0009)

Desktop first (works from 768 px). One chart per channel group, stacked, sharing a fixed time
window (1, 5 or 10 minutes) and a synced cursor that reads every value. Events are dashed markers
across every chart (red for stop, amber for power, grey otherwise) and a list beneath. Series take
`--series-1…4` in order; flags draw as filled steps in the danger and warn colours. Times are
24-hour British. A channel the page doesn't know still draws, under its group name.

## Drive mode (phone, plan 0010)

Entered from the **Drive** button on a phone; Exit leaves. Always dark (controls sit over black
video). Portrait first:

- **Top:** status chip (link, power), Fit/Fill and Exit, then STOP on the right.
- **Alert banner** beneath.
- **The picture:** full width; Fit shows the whole frame, Fill crops to fill the space. The
  distance readout sits in its bottom-left corner (calm, amber under 40 cm, red when blocking).
- **Bottom:** joystick under the left thumb, tilt under the right, Take control between them.

Landscape: the picture fills the screen and everything floats over it. Safe-area insets keep
controls clear of the notch and home bar. The status panel is a pull-up sheet from the chip.
