# Lancelot

An open platform for AI and robotics experiments on the Adeept RaspTank (ADR013, green Motor HAT
V2, Raspberry Pi 4). The robot serves a web UI and an API for driving and live video; experiments
are ordinary scripts that talk to that API from a laptop or from the robot itself.

Status: early prototype. The stack runs end to end on a Mac with fake hardware; real drivers are
next.

- **What and why:** [docs/design.md](docs/design.md)
- **How to run it:** [RUNNING.md](RUNNING.md)
- **Plans and decisions:** [docs/plans](docs/plans/README.md), [docs/decisions](docs/decisions/README.md)

Safety lives on the robot: every motion command passes a governor with a 300 ms deadman, a single
control lease, a latched e-stop and speed and joint limits.

Adeept's original code (MIT) and documents are not included; see
[adeept/adeept_rasptank](https://github.com/adeept/adeept_rasptank).
