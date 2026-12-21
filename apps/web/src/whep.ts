/**
 * Minimal WHEP player: offer receive-only video, POST the SDP, apply the answer.
 * Waits for ICE gathering so one request carries every candidate (no trickle needed on a LAN).
 */
export async function playWhep(url: string, onStream: (stream: MediaStream) => void): Promise<RTCPeerConnection> {
  const peer = new RTCPeerConnection();
  peer.addTransceiver("video", { direction: "recvonly" });
  peer.ontrack = (event) => {
    // Ask the browser to play frames as soon as they decode: this is a live control view, so a
    // smaller jitter buffer is worth the occasional stutter.
    event.receiver.jitterBufferTarget = 0;
    onStream(event.streams[0] ?? new MediaStream([event.track]));
  };
  await peer.setLocalDescription(await peer.createOffer());
  await iceGatheringComplete(peer);
  const response = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/sdp" },
    body: peer.localDescription?.sdp ?? "",
  });
  if (!response.ok) {
    peer.close();
    throw new Error(`WHEP ${response.status}`);
  }
  await peer.setRemoteDescription({ type: "answer", sdp: await response.text() });
  return peer;
}

function iceGatheringComplete(peer: RTCPeerConnection): Promise<void> {
  if (peer.iceGatheringState === "complete") return Promise.resolve();
  return new Promise((resolve) => {
    peer.addEventListener("icegatheringstatechange", () => {
      if (peer.iceGatheringState === "complete") resolve();
    });
  });
}
