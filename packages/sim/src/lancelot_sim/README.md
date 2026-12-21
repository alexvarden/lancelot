# lancelot_sim

The real robot server (same governor, API and UI) running on a MuJoCo world instead of hardware.
It runs on the Mac only. An import contract stops `lancelot_robot` from ever importing it, so
MuJoCo never reaches the Pi.

Run it with `make sim` (port 8001). `LANCELOT_SIM_SCENARIO` picks the world: `empty`,
`adult_in_room_b`, `child_in_doorway`, `dog_in_room_a`, `child_and_adult` (default), `empty` (furnished, nobody home), `bare` (the shell only, for geometry tests).

## Layout

- `world.py`: the two rooms and doorway (A a living room with wood floor, B a kitchen-diner with tiles, plastered walls), the people and dog in each scenario, the MuJoCo XML and its lighting (a ceiling light per room, window daylight, shadows).
- `world.py` also draws people and the dog from imported meshes (adult 1.75 m, child 1.0 m with a larger head, dog; geom group 5, facing their travel); rays and detections see only an invisible capsule or box per body (group 1).
- `furniture.py`: where each imported model stands (`FURNITURE`), its footprint, and the mesh geoms; every solid piece also gets an undrawn proxy box (floor to 0.4 m) so the robot and the ultrasonic meet it from every side; tables and chairs stay open underneath.
- `physics.py`: pure functions over the MuJoCo state. Skid-steer driving that stops at walls,
  the ultrasonic cone, and detections from ground truth (in frame, not hidden).
- `runner.py`: the sim thread, the only code that touches MuJoCo state. Physics at 50 Hz,
  cameras and detections at 10 Hz, into a cache read under a lock. Rendering stays off the
  server's safety loop.
- `hardware.py`: the robot's hardware ports (`Drive`, `Range`, …) backed by the runner.
- `server.py`: `lancelot-sim`, plus endpoints that only exist in the sim: `/sim` (viewer),
  `/api/frame[/overhead][/stream]`, `/api/sim/detections`, `/api/sim/pose` (ground truth).
- `overhead.py`: the overhead view's drawing (floor-to-pixel mapping, 60 s trail, heading arrow). The overhead camera draws knee-high wall stubs (geom group 4); the robot camera and ray casts see the full 2.4 m walls (group 3).
- `viewer.html`: the overhead and robot camera views side by side.

## Fidelity

The robot camera is 16:9 at 640×360 with an estimated 70° horizontal view, a slight blur, noise
and JPEG quality 70, like a cheap webcam. Otherwise kinematic, not dynamic: no slip, no battery sag, no sensor noise, perfect detections. Plan (c),
next in line, makes it more realistic.
