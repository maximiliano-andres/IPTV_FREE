import { useEffect, useRef, useState } from "react";
import {
  ChevronLeft,
  ChevronRight,
  Clock,
  History,
  ListVideo,
  Maximize2,
  Minimize2,
  PictureInPicture2,
  Play,
  Shield,
  SkipBack,
  SkipForward,
  Sparkles,
  X,
} from "lucide-react";
import { useHlsPlayer } from "../hooks/useHlsPlayer";
import type { Channel, PlaybackRequest } from "../types/iptv";

interface VideoStageProps {
  playback: PlaybackRequest | null;
  useProxy: boolean;
  onToggleProxy: (val: boolean) => void;
  featuredChannels: Channel[];
  lastWatched: Channel | null;
  onPlayChannel: (ch: Channel) => void;
  onStopPlayback: () => void;
  globalNotice: string;
  canStepChannel: boolean;
  onPrevChannel: () => void;
  onNextChannel: () => void;
  theaterMode: boolean;
  onToggleTheater: () => void;
  onOpenGuide: () => void;
  sleepSecondsLeft: number | null;
  onSetSleepTimer: (minutes: number) => void;
}

function formatCountdown(totalSeconds: number): string {
  const m = Math.floor(totalSeconds / 60);
  const s = totalSeconds % 60;
  return `${m}:${String(s).padStart(2, "0")}`;
}

export function VideoStage({
  playback,
  useProxy,
  onToggleProxy,
  featuredChannels,
  lastWatched,
  onPlayChannel,
  onStopPlayback,
  globalNotice,
  canStepChannel,
  onPrevChannel,
  onNextChannel,
  theaterMode,
  onToggleTheater,
  onOpenGuide,
  sleepSecondsLeft,
  onSetSleepTimer,
}: VideoStageProps) {
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const [heroIndex, setHeroIndex] = useState(0);
  const { statusKind, statusMessage, levels, selectedLevel, setQualityLevel } = useHlsPlayer(
    videoRef,
    playback,
    useProxy
  );

  const heroPool = featuredChannels.slice(0, 5);
  const safeHeroIdx = heroPool.length > 0 ? heroIndex % heroPool.length : 0;
  const heroChannel = heroPool[safeHeroIdx] || null;
  const pipSupported = typeof document !== "undefined" && Boolean(document.pictureInPictureEnabled);

  // Atajos del reproductor: Espacio (pausa/play), M (mute), F (pantalla completa)
  useEffect(() => {
    if (!playback) return;
    const onKeyDown = (e: KeyboardEvent) => {
      const tag = (e.target as HTMLElement | null)?.tagName;
      if (tag === "INPUT" || tag === "SELECT" || tag === "TEXTAREA") return;
      const video = videoRef.current;
      if (!video) return;

      if (e.code === "Space" && tag !== "BUTTON") {
        e.preventDefault();
        if (video.paused) {
          video.play().catch(() => {});
        } else {
          video.pause();
        }
      } else if (e.key === "m" || e.key === "M") {
        video.muted = !video.muted;
      } else if (e.key === "f" || e.key === "F") {
        e.preventDefault();
        if (document.fullscreenElement) {
          document.exitFullscreen().catch(() => {});
        } else {
          video.requestFullscreen().catch(() => {});
        }
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [playback]);

  const handleTogglePip = async () => {
    const video = videoRef.current;
    if (!video || !pipSupported) return;
    try {
      if (document.pictureInPictureElement) {
        await document.exitPictureInPicture();
      } else {
        await video.requestPictureInPicture();
      }
    } catch {
      // Algunos navegadores bloquean PiP si el video aún no cargó metadata
    }
  };

  return (
    <section className={`dplus-hero-wrap ${theaterMode ? "is-theater" : ""}`}>
      {playback ? (
        <div className="dplus-player-stage">
          <div className={`cinema-frame ${statusKind === "playing" ? "is-playing" : ""}`}>
            <video ref={videoRef} controls playsInline className="visible" />
          </div>

          <div className="now-playing-bar">
            <div className="np-left">
              <div className={`status-indicator ${statusKind}`} />
              <div className="np-meta">
                <h3>{playback.title}</h3>
                <p className={`np-status ${statusKind === "error" ? "is-error" : ""}`}>
                  {statusMessage}
                </p>
              </div>
            </div>

            <div className="np-actions">
              {levels.length > 1 && (
                <select
                  className="glass-select quality-select"
                  value={selectedLevel}
                  onChange={(e) => setQualityLevel(Number(e.target.value))}
                  aria-label="Calidad de video"
                  title="Seleccionar resolución HLS"
                >
                  <option value={-1}>Calidad: Auto</option>
                  {levels.map((lvl) => (
                    <option key={lvl.index} value={lvl.index}>
                      {lvl.label}
                    </option>
                  ))}
                </select>
              )}

              <div className="sleep-wrap" title="Temporizador de apagado automático">
                <Clock size={14} className="sleep-icon" />
                {sleepSecondsLeft !== null ? (
                  <button
                    type="button"
                    className="sleep-active-pill"
                    onClick={() => onSetSleepTimer(0)}
                    title="Clic para cancelar el temporizador"
                  >
                    <span>{formatCountdown(sleepSecondsLeft)}</span>
                    <X size={13} />
                  </button>
                ) : (
                  <select
                    className="glass-select sleep-select"
                    value={0}
                    onChange={(e) => onSetSleepTimer(Number(e.target.value))}
                    aria-label="Temporizador de apagado"
                  >
                    <option value={0}>Apagado</option>
                    <option value={15}>15 min</option>
                    <option value={30}>30 min</option>
                    <option value={60}>60 min</option>
                    <option value={90}>90 min</option>
                  </select>
                )}
              </div>

              <div className="np-stepper" role="group" aria-label="Control de canales">
                <button
                  type="button"
                  className="btn-icon-sq"
                  onClick={onOpenGuide}
                  title="Guía rápida de canales (tecla G)"
                  aria-label="Abrir guía rápida de canales"
                >
                  <ListVideo size={16} />
                </button>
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
                {pipSupported && (
                  <button
                    type="button"
                    className="btn-icon-sq"
                    onClick={handleTogglePip}
                    title="Picture-in-Picture (ventana flotante)"
                    aria-label="Picture-in-Picture"
                  >
                    <PictureInPicture2 size={16} />
                  </button>
                )}
                <button
                  type="button"
                  className={`btn-icon-sq ${theaterMode ? "active" : ""}`}
                  onClick={onToggleTheater}
                  title={theaterMode ? "Salir de modo cine (tecla T)" : "Modo cine (tecla T)"}
                  aria-label={theaterMode ? "Salir de modo cine" : "Modo cine"}
                >
                  {theaterMode ? <Minimize2 size={16} /> : <Maximize2 size={16} />}
                </button>
                <button
                  type="button"
                  className="btn-icon-sq"
                  onClick={onStopPlayback}
                  title="Cerrar reproductor"
                  aria-label="Cerrar reproductor"
                >
                  <X size={16} />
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
      ) : (
        <div className="dplus-hero-banner">
          <div className="hero-bg-mesh" aria-hidden="true" />

          <div className="hero-content">
            <span className="hero-eyebrow">
              <Sparkles size={13} />
              <span>EN VIVO · ALTA DEFINICIÓN</span>
            </span>

            <h2 className="hero-title">
              {heroChannel ? heroChannel.name : "Explora TV en vivo sin límites"}
            </h2>
            <p className="hero-desc">
              {heroChannel
                ? `${heroChannel.group || "Transmisión en directo"} · ${globalNotice}`
                : globalNotice}
            </p>

            <div className="hero-cta-row">
              {heroChannel && (
                <button
                  type="button"
                  className="hero-play-btn"
                  onClick={() => onPlayChannel(heroChannel)}
                >
                  <Play size={18} fill="currentColor" />
                  <span>Ver ahora</span>
                </button>
              )}

              {lastWatched && lastWatched.url !== heroChannel?.url && (
                <button
                  type="button"
                  className="hero-resume-btn"
                  onClick={() => onPlayChannel(lastWatched)}
                >
                  <History size={15} />
                  <span>Seguir viendo: {lastWatched.name}</span>
                </button>
              )}

              {heroPool
                .filter((_, idx) => idx !== safeHeroIdx)
                .slice(0, lastWatched ? 2 : 3)
                .map((ch) => (
                  <button
                    key={`${ch.id}-${ch.url}`}
                    type="button"
                    className="hero-secondary-btn"
                    onClick={() => onPlayChannel(ch)}
                  >
                    <Play size={14} />
                    <span>{ch.name}</span>
                  </button>
                ))}
            </div>

            {heroPool.length > 1 && (
              <div className="hero-carousel-controls" aria-label="Cambiar destacado">
                <button
                  type="button"
                  className="btn-icon-sq hero-nav-btn"
                  onClick={() => setHeroIndex((i) => (i - 1 + heroPool.length) % heroPool.length)}
                  aria-label="Destacado anterior"
                >
                  <ChevronLeft size={16} />
                </button>
                <div className="hero-dots">
                  {heroPool.map((ch, idx) => (
                    <button
                      key={`${ch.id}-${ch.url}`}
                      type="button"
                      className={`hero-dot ${idx === safeHeroIdx ? "active" : ""}`}
                      onClick={() => setHeroIndex(idx)}
                      aria-label={`Ver destacado ${idx + 1}: ${ch.name}`}
                    />
                  ))}
                </div>
                <button
                  type="button"
                  className="btn-icon-sq hero-nav-btn"
                  onClick={() => setHeroIndex((i) => (i + 1) % heroPool.length)}
                  aria-label="Siguiente destacado"
                >
                  <ChevronRight size={16} />
                </button>
              </div>
            )}
          </div>

          {heroChannel?.logo && (
            <div className="hero-logo-card" aria-hidden="true">
              <img
                src={heroChannel.logo}
                alt=""
                onError={(e) => {
                  (e.currentTarget as HTMLImageElement).style.display = "none";
                }}
              />
            </div>
          )}
        </div>
      )}
    </section>
  );
}
