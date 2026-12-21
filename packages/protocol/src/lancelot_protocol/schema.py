"""Export JSON Schema for the types the web UI uses. TypeScript types are generated from it."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from pydantic import BaseModel, ConfigDict

from lancelot_protocol.history import HistoryResponse, SessionSummary
from lancelot_protocol.inventory import Inventory
from lancelot_protocol.messages import ClientMessage, ServerMessage


class ProtocolBundle(BaseModel):
    """Not sent on the wire: a single root so one schema file carries every shared type.

    Exported in serialization mode so fields with defaults (like `type`) are required in the
    generated TypeScript, which lets the UI narrow unions on `type`.
    """

    model_config = ConfigDict(title="Protocol")

    client_message: ClientMessage
    server_message: ServerMessage
    inventory: Inventory
    history: HistoryResponse
    sessions: list[SessionSummary]


def protocol_json_schema() -> str:
    """Return the bundle's JSON Schema as stable, sorted text (so diffs are meaningful)."""
    return (
        json.dumps(ProtocolBundle.model_json_schema(mode="serialization"), indent=2, sort_keys=True)
        + "\n"
    )


def main() -> None:
    """Write the schema to the path given as the first argument."""
    target = Path(sys.argv[1])
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(protocol_json_schema())


if __name__ == "__main__":
    main()
