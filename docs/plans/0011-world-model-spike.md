# 0011 — World model spike: what the Pi can see, remember and recognise

Status: draft
Created: 2026-12-21
Type: spike (answers questions with measurements; scripts in `spikes/0011-world-model/`, not shipped)
Prototype: none
Branch: plan/0011-world-model-spike
Order: after 0010 (Alex)

## Goal

Measure on the Pi 4 alone, with no gyro and no markers, how well the robot can:
1. know its own motion from the camera and ultrasonic;
2. build a map of a room, remember objects, and recognise places;
3. detect and tell apart **Alex, his three-year-old son and the dog**.

Each answer is a number that decides the world-model design (plan 0012) and the behaviours: follow
Alex, move away from the child, ignore the dog (plan 0013).

## Decisions so far (2026-12-21)

| Question | Alex |
|---|---|
| Gyro / IMU | "no gyro". Heading must come from the camera. |
| What persistence means | a map of the room, object memory and place memory: all three ("a, b and c") |
| Markers | "no markers. but we can try use visual cues". Natural features only. The home is mostly static. |
| People and animals | "one dog, my young son (3 years old) and me … detect and classify" |
| Behaviours (later plan) | "follow me, run away from 3 year old and ignore the dog" |
| Order | after 0010 |

## Questions the spike answers

| # | Question | Experiment | Measured |
|---|---|---|---|
| Q1 | **Heading from the camera:** how well can it tell how far it turned? | Spin on the spot by hand-checked 90°, 180° and 360° turns, 5 each; estimate yaw by matching ORB features between frames (320×240) | yaw error per turn (°); share of turns where tracking fails (blank walls) |
| Q2 | **Distance from the ultrasonic:** can the change in distance to what's ahead measure forward travel? | Drive straight at a wall from 2 m, 5 runs, tape-measured | error vs tape (cm); how often a dropout or angle spoils it |
| Q3 | **Spin-scan:** does a 360° ultrasonic sweep look like the room? | Spin slowly in 3 rooms, sample distance with the Q1 heading; plot the ring against a hand sketch | does the ring match walls and furniture (judged with Alex); time per sweep |
| Q4 | **Detector on the Pi:** how fast can it detect person, dog and objects? | YOLO "nano" class (COCO: person, dog, chair, …) via NCNN and ONNX Runtime at 320 and 416 px, with video streaming at the same time | fps; CPU and temperature after 10 min; whether the video still holds 25 fps |
| Q5 | **Adult vs child vs dog**, with no faces: does size settle it? | Alex, son and dog at 1–3 m; estimate real height from box height, distance (ultrasonic when they're ahead, else the box's foot point on the floor) and the camera's field of view | height estimates per person and distance; how often adult and child are confused |
| Q6 | **Keeping track of who's who** while they move: does clothing colour plus position hold an identity across frames? | Short sessions with two people moving | identity switches per minute |
| Q7 | **Place memory:** can it recognise a spot it has seen before? | Snapshots at 10 places in the house; revisit each from a slightly different pose; compare image fingerprints (ORB bag of words vs a small CNN embedding) | correct recognitions out of 10; false matches; time per comparison |
| Q8 | **Frames for vision** without decoding the webcam twice | Try the Pi's hardware MJPEG decoder, or one decode shared by the video and vision | CPU saved |

## Approach

- A **spike**: quick scripts that measure, run on the robot, results written to
  `docs/spikes/0011-results.md` with the numbers and screenshots. Nothing here ships; plan 0012
  builds the real thing from what worked.
- **On the Pi only.** The Mac joins later for heavier models (monocular depth, bigger detectors)
  if the measurements show the Pi can't do something well enough.
- **No faces, no biometrics.** Telling adult from child uses size and position. Face
  recognition is out of scope; it would mean storing face data of a child.
- **Images of people stay on the robot.** Spike recordings are kept in `~/lancelot/spikes/` on
  the robot, never committed to the public repo, and deleted at the end of the spike unless Alex
  says otherwise. The results doc uses numbers and plots, not photos of the family.
- **Safety while testing:** every driving experiment is supervised, at low speed, with the obstacle
  stop on. Detection experiments (Q4–Q6) use a still robot.

## Tasks

- [ ] Spike scaffold: `spikes/0011-world-model/` (run on the robot; README with how to run each)
- [ ] Q8 frame source first (everything else uses it)
- [ ] Q1 camera yaw; Q2 ultrasonic travel; Q3 spin-scan rings (with Alex)
- [ ] Q4 detector speed (NCNN vs ONNX Runtime, 320/416 px) with video on
- [ ] Q5 height-based adult/child/dog (with Alex, son and dog; Alex present throughout)
- [ ] Q6 identity tracking; Q7 place recognition
- [ ] `docs/spikes/0011-results.md`: numbers, verdict per question, recommended design for 0012
- [ ] Recordings deleted from the robot (or kept by Alex's choice)

## Acceptance criteria

- [ ] Every question Q1–Q8 has a measured number and a verdict (works / works with limits /
      needs the Mac / doesn't work).
- [ ] A recommended design for plan 0012 (world model) and a feasibility note for plan 0013
      (follow / avoid / ignore), reviewed with Alex.
- [ ] No images of people in the repo; spike recordings handled as above.

## Evals affected

None yet. Detection and identity become evals in 0012/0013, with recorded clips as fixtures if
Alex agrees.

## Docs to update

`docs/spikes/0011-results.md` (new), journal, design.md (world model section, after the spike).

## Log

- 2026-12-21: Drafted from Alex's answers (table above). Behaviour safety rules, to be written into
  plan 0013:
  - autonomy only while Alex has switched it on in the UI
  - a lower speed cap
  - "run away" means turn away, then drive forward with the obstacle stop active, never reverse
    blind (there's no rear sensor)
  - stop when the target is lost
  - STOP always available
