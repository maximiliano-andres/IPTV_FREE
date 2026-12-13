import { useRef } from "react";
import { Maximize2, Minimize2, Play, Shield, SkipBack, SkipForward, Tv } from "lucide-react";
import { useHlsPlayer } from "../hooks/useHlsPlayer";
import type { Channel, PlaybackRequest } from "../types/iptv";

interface VideoStageProps {
  playback: PlaybackRequest | null;
  useProxy: boolean;
  onToggleProxy: (val: boolean) => void;
  quickPicks: Channel[];
  onQuickPlay: (ch: Channel) => void;
  globalNotice: string;
  canStepChannel: boolean;
  onPrevChannel: () => void;
  onNextChannel: () => void;
  theaterMode: boolean;
  onToggleTheater: () => void;
}

export function VideoStage({
  playback,
  useProxy,
  onToggleProxy,
  quickPicks,
  onQuickPlay,
  globalNotice,
  canStepChannel,
  onPrevChannel,
  onNextChannel,
  theaterMode,
  onToggleTheater,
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
                    <Play size={14} />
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

        <div className="np-actions">
          <div className="np-stepper" role="group" aria-label="Cambiar canal">
            <button
              type="button"
              className="btn-icon-sq"
              onClick={onPrevChannel}
              disabled={!canStepChannel}
              title="Canal anterior (tecla [ )"
              aria-label="Canal anterior"
            >
              <SkipBack size={16} />
            </button>
            <button
              type="button"
              className="btn-icon-sq"
              onClick={onNextChannel}
              disabled={!canStepChannel}
              title="Canal siguiente (tecla ] )"
              aria-label="Canal siguiente"
            >
              <SkipForward size={16} />
            </button>
            <button
              type="button"
              className={`btn-icon-sq ${theaterMode ? "active" : ""}`}
              onClick={onToggleTheater}
              title={theaterMode ? "Salir de modo cine (tecla T)" : "Modo cine (tecla T)"}
              aria-label={theaterMode ? "Salir de modo cine" : "Modo cine"}
            >
              {theaterMode ? <Minimize2 size={16} /> : <Maximize2 size={16} />}
            </button>
          </div>

          <label
            className="proxy-switch"
            title="Reenvía el stream por tu backend FastAPI para evitar errores CORS"
          >
            <Shield size={15} />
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
    </div>
  );
}
