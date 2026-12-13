import { useRef } from "react";
import { Play, Shield, Tv } from "lucide-react";
import { useHlsPlayer } from "../hooks/useHlsPlayer";
import type { Channel, PlaybackRequest } from "../types/iptv";

interface VideoStageProps {
  playback: PlaybackRequest | null;
  useProxy: boolean;
  onToggleProxy: (val: boolean) => void;
  quickPicks: Channel[];
  onQuickPlay: (ch: Channel) => void;
  globalNotice: string;
}

export function VideoStage({
  playback,
  useProxy,
  onToggleProxy,
  quickPicks,
  onQuickPlay,
  globalNotice,
}: VideoStageProps) {
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const { statusKind, statusMessage } = useHlsPlayer(videoRef, playback, useProxy);

  return (
    <div className="stage-wrapper">
      <div className={`cinema-frame ${statusKind === "playing" ? "is-playing" : ""}`}>
        <video
          ref={videoRef}
          controls
          playsInline
          className={playback ? "visible" : "hidden-video"}
        />

        {!playback && (
          <div className="hero-empty">
            <div className="hero-orb">
              <Tv size={32} />
            </div>
            <h2>Listo para reproducir en alta definición</h2>
            <p>{globalNotice}</p>

            {quickPicks.length > 0 && (
              <div className="quick-picks">
                {quickPicks.slice(0, 4).map((ch) => (
                  <button
                    key={ch.id}
                    type="button"
                    className="quick-chip"
                    onClick={() => onQuickPlay(ch)}
                  >
                    <Play size={13} />
                    <span>{ch.name}</span>
                  </button>
                ))}
              </div>
            )}
          </div>
        )}
      </div>

      <div className="now-playing-bar">
        <div className="np-left">
          <div className={`status-indicator ${statusKind}`} />
          <div className="np-meta">
            <h3>{playback ? playback.title : "Sin reproducción activa"}</h3>
            <p className={`np-status ${statusKind === "error" ? "is-error" : ""}`}>
              {playback ? statusMessage : globalNotice}
            </p>
          </div>
        </div>

        <label
          className="proxy-switch"
          title="Reenvía el stream por tu backend FastAPI para evitar errores CORS"
        >
          <Shield size={14} />
          <span>Proxy CORS</span>
          <input
            type="checkbox"
            checked={useProxy}
            onChange={(e) => onToggleProxy(e.target.checked)}
          />
          <span className="switch-track">
            <span className="switch-thumb" />
          </span>
        </label>
      </div>
    </div>
  );
}
