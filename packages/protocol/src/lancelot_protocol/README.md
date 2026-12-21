# lancelot_protocol

The shared contract. Imports nothing else of ours.

- `config.py`: the `robot.toml` model. Every part is optional; absent means not fitted.
- `messages.py`: WebSocket messages, a discriminated union on `type` in each direction.
- `inventory.py`: what the robot tells clients about its fitted parts (`GET /api/inventory`).
- `schema.py`: exports JSON Schema for the UI; `make gen` turns it into TypeScript.
