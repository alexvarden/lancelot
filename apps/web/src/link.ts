import type { ClientMessage, ServerMessage } from "./gen/protocol";

/** The control WebSocket. Parses server messages and hands them to one listener. */
export class RobotLink {
  private socket: WebSocket;

  constructor(onMessage: (message: ServerMessage) => void, onState: (open: boolean) => void) {
    const scheme = location.protocol === "https:" ? "wss" : "ws";
    this.socket = new WebSocket(`${scheme}://${location.host}/ws`);
    this.socket.onopen = () => onState(true);
    this.socket.onclose = () => onState(false);
    this.socket.onmessage = (event: MessageEvent<string>) => {
      onMessage(JSON.parse(event.data) as ServerMessage);
    };
  }

  send(message: ClientMessage): void {
    if (this.socket.readyState === WebSocket.OPEN) this.socket.send(JSON.stringify(message));
  }

  close(): void {
    this.socket.close();
  }
}
