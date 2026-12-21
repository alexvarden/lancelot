# Architecture overview

The full picture (what runs where, components, safety, video, API) is in `../design.md`. In short:

- **Robot (Pi 4):** `lancelot-robot` (FastAPI) owns motors and servos through `SafetyGovernor` and
  serves the UI and API; `mediamtx` owns the camera and serves WebRTC and RTSP.
- **Mac:** builds and deploys; runs the whole stack with fakes (`make dev`); runs experiment
  scripts against the API.
- **Contract:** `packages/protocol` (Pydantic) → JSON Schema → `apps/web/src/gen` (TypeScript).
- **Boundaries** (import-linter): `protocol` imports nothing of ours; `client` never imports
  `robot`; `safety` imports no hardware or server code.
