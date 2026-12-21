import { useEffect, useRef } from "preact/hooks";
import type { VideoState } from "../robot/model";
import { videoStatus } from "./status";

export interface VideoPaneProps {
  state: VideoState;
  stream: MediaStream | null;
  /** Prototype only: draw a stand-in picture when there is no real stream. */
  mock?: boolean;
}

/** The live picture, or a calm placeholder saying why there isn't one. */
export function VideoPane({ state, stream, mock = false }: VideoPaneProps) {
  const video = useRef<HTMLVideoElement>(null);
  useEffect(() => {
    if (video.current) video.current.srcObject = stream;
  }, [stream]);
  const status = videoStatus(state);
  return (
    <div class="video">
      {stream ? (
        <video ref={video} autoplay muted playsInline />
      ) : mock && state === "playing" ? (
        <div class="video-mock" aria-label="Camera (mock picture)" />
      ) : null}
      {state !== "playing" && (
        <div class={`video-overlay tone-${status.tone}`} role="status">
          {status.text}
        </div>
      )}
    </div>
  );
}
