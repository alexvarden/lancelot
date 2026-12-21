# 0016 — A representative sim: a home the agent can reason about

Status: stopped (phase 1 partly done, 2026-12-21)
Created: 2026-12-21
Prototype: required → the rendered frames themselves, reviewed by Alex before phase 2
Branch: plan/0016-representative-sim

## Goal

The agent sees a home that reads as a home: furnished rooms, and people and a dog that look like
people and a dog. Its camera frame looks like the real webcam's. Then we can judge its reasoning
when it's given a classification, instead of watching it guess at grey boxes.

The sim is not here to test YOLO. Detections stay ground-truth classifications by default; the
point is what the agent does with them (Alex, 2026-12-21).

## Why (what's wrong now)

Frames from `make sim`, 2026-12-21:
- The robot camera sees a washed-out white floor and flat grey walls: no texture, shadow or
  clutter. Nothing in it says "living room" or "hallway".
- People are capsules and the dog is a box. The robot is a green box.
- The overhead view is over-lit, and the 2.4 m walls' tops cover a third of it.
- The camera is 4:3 at 320×240; the real webcam is 16:9 (1080p MJPEG).
- The robot moves exactly as commanded and the ultrasonic is exact to the millimetre.

## Scope

- In, phase 1 (looks):
  - Generic, furnished rooms: a living room (sofa, coffee table, rug, shelves, TV unit), a hallway
    and a kitchen, joined by doorways. Wood floor, carpet, painted walls, skirting boards.
  - Lighting that matches a home: a ceiling light per room, daylight from a window, shadows,
    exposure that doesn't wash out.
  - Free-licence (CC0) 3D models: furniture, an adult, a child and a dog. Each download is listed
    with its source, licence and size, and Alex approves it first.
  - The robot camera matches the real one: 16:9, the webcam's field of view, 15 cm high, with mild
    blur, noise and JPEG artefacts.
  - The robot looks like the RaspTank (tracks, chassis, camera bracket), so the overhead view
    reads.
  - An overhead view for watching: walls cut away above knee height, the robot's heading, and a
    trail of where it's been.
  - Detections: ground truth by default; a switch to run YOLO on the rendered frame instead
    (`--detector truth|yolo`), for curiosity, not acceptance.
- In, phase 2 (behaves), after Alex reviews phase 1:
  - Movement like the real robot: turning slower than driving straight, slip on turns, one track
    slightly weaker (drift), speed falling as the battery runs down.
  - The ultrasonic like the real one: noise, missed echoes off soft or angled surfaces (the sofa),
    occasional dropouts.
  - A brownout: the robot stops mid-run, like the deadman firing.
  - These use estimates, named as such in one table, to calibrate later.
- Out:
  - Testing or tuning YOLO (not the point, see Goal).
  - Walking animation: people glide along their routes as rigid models.
  - Calibrating against the real robot: once it's back on USB-C and the dead track is found, a
    small follow-up replaces the estimates in the table.
  - Scenario evals and scoring: plan (b). Family directives in the sim: plan (a).
  - A different renderer (Blender, Isaac): MuJoCo's, with textures and post-processing, first.

## Boundaries

- Owns: `packages/sim/**`, `docs/plans/0016-representative-sim.md`, ADR 0015, the sim section of
  `RUNNING.md`.
- Interfaces: `/api/sim/detections` keeps its shape. Frames become 16:9 (the agent resizes by
  width already). New: `/api/sim/scenarios`. Scenario names change with the new rooms.
- Depends on: plans 0014 and 0015 merged.
- Integrator requests: `--detector` in `scripts/agent/prototype.py`.

## Approach

MuJoCo stays (ADR 0011). It loads OBJ meshes and PNG textures, and renders lights and shadows.
That's enough for rooms that read as rooms; it isn't photoreal, and the camera post-processing
(blur, noise, JPEG) closes some of the gap.

Assets: candidate sources are Poly Haven (CC0 textures and models) and Kenney and Quaternius (CC0
furniture, people and animals). The repo blocks files over 500 KB, so two options:
- Commit downsized assets (512 px textures, decimated meshes) with a `LICENCES.md`. The sim works
  from a clean checkout, and CI renders the same world. **Recommended.**
- A fetch script with pinned URLs and checksums, assets git-ignored. Smaller repo, but a clean
  checkout needs network access, and the files may vanish upstream.

Recorded as ADR 0015.

Checking that it reads as a home, objectively: the local model describes 10 frames from the robot
camera with no hint, and we count how many name the right room and what's in it. Today's frames
should fail that; phase 1's should pass. Local Ollama, so it's free.

## Tasks

Phase 1
- [x] List the candidate assets (name, source, licence, size). Waiting on Alex to approve the downloads.
- [x] ADR 0015: how assets are stored.
- [x] Lighting: dim headlight, a shadow-casting ceiling light per room, window daylight, a
      mid-tone floor (robot-frame floor brightness 122 of 255, was near white). Follow-up: shadow
      edges are stair-stepped (shadow map resolution).
- [x] Rooms, furniture, textures: room A a living room, room B a kitchen-diner, wood and tile
      floors, plaster walls. Solid furniture blocks driving and the ultrasonic from every side;
      tables and chairs only by their legs. A `bare` scenario keeps the empty shell for wall tests.
- [x] People and dog models (adult 1.75 m; child 1.0 m, a scaled adult with a 1.5× head and
      0.9× legs; the dog), with simple invisible shapes inside for rays and occlusion.
- [ ] The robot's own model (tracks, chassis, camera bracket).
- [x] The robot camera: 16:9, 70° horizontal (an estimate), blur, noise, JPEG quality 70.
- [x] The overhead view: walls cut to 0.4 m in that view only (rays and the robot camera see full
      walls), heading arrow, 60 s trail.
- [x] `--detector truth|yolo` (truth by default in the sim; refused without it).
- [x] The frame-description check (`make describe-frames LABEL=before|after`). Before: 0/10.
      After: waits for the furnished world.
- [ ] Gate passes; Alex reviews the frames and the viewer. **Gate to phase 2.**

Phase 2
- [ ] Estimates table (turn rate, slip, drift, battery curve, ultrasonic noise and dropout
      rates), each marked "estimate, calibrate later".
- [ ] Movement, ultrasonic and brownout models, each switchable off for tests.
- [ ] Tests: the robot drifts, slips and slows as the table says; a dropout trips the governor's
      no-reading stop.

## Acceptance criteria

- [ ] Robot-camera frames show furnished rooms with texture and shadow, not white floor and grey
      walls (before and after images in the log).
- [ ] In at least 8 of 10 frames the local model names the room and two or more things in it,
      with no hint.
- [ ] An adult, a child and a dog are recognisable as such in the robot camera (Alex's judgement).
- [ ] Sim frames are 16:9 with the real webcam's field of view.
- [ ] The overhead view shows the whole layout, the robot's heading and its trail.
- [ ] Ground-truth detections unchanged in shape; `--detector yolo` works.
- [ ] Phase 2: each behaviour in the estimates table has a test, and can be switched off.
- [ ] `make sim` from a clean checkout works with no network access (if assets are committed).
- [ ] The full gate passes. Physics and sensors stay off the robot's safety loop.

## Evals affected

None yet. Plan (b) builds scored scenario evals on these worlds.

## Docs to update

`packages/sim/src/lancelot_sim/README.md` (layout, fidelity), RUNNING.md (scenarios, outputs),
ADR 0015, `LICENCES.md` for the assets.

## Log

- 2026-12-21: Alex, on the current sim: "the sims are terrible, can we make them more
  representive." Answers to the interview: "1) a 2) a 3) a 4) c 5) - we arent here to test yolo we
  want to see an agents reasoning given a classification". That is:
  1. Looks first, then movement and sensors.
  2. Generic furnished rooms, not his home.
  3. Free-licence 3D models for the people and the dog.
  4. Both detectors, switchable.
  5. No YOLO accuracy target; ground-truth classification is the default.
- Resolved below. Was open: asset storage (committed and downsized, recommended; or fetched). Whether
  classification noise (a child reported as an adult, a missed detection) belongs here or in
  plan (b)'s evals: recommended (b), as it tests reasoning rather than the world.
- 2026-12-21: Alex: "1) approved 2) a 3) b 4) drop it 5) approved". Plan approved. Assets: committed and downsized, with a licence file (ADR 0015). Classification noise goes in plan (b)'s evals, not here.
- Alex: "can you switch to sonnet for execution of this and keep tasks small". Each task is done by a Sonnet agent, one at a time, reviewed before the next.
- 2026-12-21: Frame-description check, before: 0/10 pass. `scripts/sim/describe_frames.py` (`make describe-frames LABEL=before`) renders ten poses of `child_and_adult` and asks `qwen3.5:35b-a3b` with no hint; the expectations table in that script is what the furnished world must meet (8/10 needed). Frames and answers: `docs/plans/0016-frames/before/`. Latency 8.6-25.4 s per call. Examples: "This appears to be a narrow hallway or perhaps a basement storage area ... two large vertical cylinders, one blue and one red, that resemble gas tanks" (a_to_doorway); "the corner of an empty room or hallway ... only the intersection of a plain, light-colored wall and a brown floor" (a_corner); "a sparsely furnished room, possibly a playroom or storage area, ... a large brown cardboard box ... a tall blue inflatable cylinder" (b_from_doorway). The people read as cylinders.
- 2026-12-21: Alex: "1) yes download them 2) b". Downloads approved: Kenney Furniture Kit (kenney.nl), Quaternius Background Posed Humans (quaternius.com), Quaternius Animated Animals Low Poly with the dog (opengameart.org), ambientCG WoodFloor064, Carpet001, PaintedPlaster017, Tiles107 (1K JPG). The child is a posed adult scaled to 1.0 m with a larger head.
- 2026-12-21: The Quaternius posed-humans Google Drive download hit "Quota exceeded". Alex: "b": he downloads Male_Standing and Female_Standing (OBJ + MTL) himself from the approved Drive folder.
- 2026-12-21: People models from Alex's download (Drive zips, sha256 Female b72d94f8…, Male 12ef5aa3…). Adult height changes from 1.5 m to 1.75 m; Alex: "1.75 m is fine". Child stays 1.0 m.
- 2026-12-21: Frame-description check, after: 1/10 by the strict score (before: 0/10). The
  answers improved a lot: the model now names legs and shoes of people, a blue shirt, a striped rug,
  a potted plant, shelving, tiles and kitchen cabinets. Two scoring faults are mine: two poses look
  through the doorway into the other room but expect their own room, and whole-word matching misses
  "shelving" and "runners". One finding is real: from 15 cm up the living room reads as a bedroom
  (the sofa side-on looks like a low bed). Latency 8–47 s per call with thinking on.
- 2026-12-21: Alex: "i dont think this sim work stream is adding much value", then "yeah finish up
  heere, commit and lets move to test in the real world next, when we have data we can train with
  that." Plan stopped. Done: camera, lighting, overhead view, detector switch, frame check, assets,
  furnished rooms with solid furniture, people and dog. Dropped: the robot's own model, a re-run
  with the scoring fixed, and phase 2 (motion and sensor faults). The acceptance criteria are not
  met and won't be. Next: testing on the real robot, collecting data to learn from.
