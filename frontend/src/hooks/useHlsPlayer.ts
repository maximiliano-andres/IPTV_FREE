import { useCallback, useEffect, useRef, useState } from "react";
import type HlsType from "hls.js";
import { api } from "../services/api";
import type { PlaybackRequest, PlayerStatusKind } from "../types/iptv";

export interface QualityLevel {
  index: number;
  height: number;
  label: string;
}

interface PlayerState {
  statusKind: PlayerStatusKind;
  statusMessage: string;
  activeMode: "proxy" | "direct" | null;
  levels: QualityLevel[];
  selectedLevel: number;
}

const MAX_MEDIA_RECOVERIES = 3;
const MAX_NETWORK_RECOVERIES = 2;
const MAX_WATCHDOG_RECOVERIES = 2;
const WATCHDOG_INTERVAL_MS = 3000;
const WATCHDOG_STALL_TICKS = 4; // 4 * 3s = 12 segundos congelado
const AUDIO_PREFS_KEY = "iptv_studio_audio_v1";

let cachedHlsCtor: typeof HlsType | null = null;
async function loadHls(): Promise<typeof HlsType> {
  if (!cachedHlsCtor) {
    const mod = await import("hls.js");
    cachedHlsCtor = mod.default;
  }
  return cachedHlsCtor;
}

function restoreAudioPrefs(video: HTMLVideoElement): void {
  try {
    const raw = window.localStorage.getItem(AUDIO_PREFS_KEY);
    if (!raw) return;
    const prefs = JSON.parse(raw) as { volume?: number; muted?: boolean };
    if (typeof prefs.volume === "number" && prefs.volume >= 0 && prefs.volume <= 1) {
      video.volume = prefs.volume;
    }
    if (typeof prefs.muted === "boolean") {
      video.muted = prefs.muted;
    }
  } catch {
    // Ignorar errores de storage
  }
}

function saveAudioPrefs(video: HTMLVideoElement): void {
  try {
    window.localStorage.setItem(
      AUDIO_PREFS_KEY,
      JSON.stringify({ volume: video.volume, muted: video.muted })
    );
  } catch {
    // Ignorar errores de storage
  }
}

export function useHlsPlayer(
  videoRef: React.RefObject<HTMLVideoElement | null>,
  playback: PlaybackRequest | null,
  useProxy: boolean
) {
  const hlsRef = useRef<HlsType | null>(null);
  const [state, setState] = useState<PlayerState>({
    statusKind: "idle",
    statusMessage: "Selecciona un canal para comenzar.",
    activeMode: null,
    levels: [],
    selectedLevel: -1,
  });

  const setQualityLevel = useCallback((levelIndex: number) => {
    if (hlsRef.current) {
      hlsRef.current.currentLevel = levelIndex;
    }
    setState((prev) => ({ ...prev, selectedLevel: levelIndex }));
  }, []);

  useEffect(() => {
    const video = videoRef.current;
    if (!video || !playback) return;

    let cancelled = false;
    let watchdogTimer: number | null = null;
    let lastVideoTime = -1;
    let stalledTicks = 0;
    let watchdogRecoveries = 0;

    restoreAudioPrefs(video);
    const onVolumeChange = () => saveAudioPrefs(video);
    video.addEventListener("volumechange", onVolumeChange);

    const stopWatchdog = () => {
      if (watchdogTimer !== null) {
        window.clearInterval(watchdogTimer);
        watchdogTimer = null;
      }
    };

    const cleanup = () => {
      stopWatchdog();
      if (hlsRef.current) {
        hlsRef.current.destroy();
        hlsRef.current = null;
      }
      video.pause();
      video.removeAttribute("src");
      video.load();
    };

    const startWatchdog = (tryProxy: boolean) => {
      stopWatchdog();
      lastVideoTime = video.currentTime;
      stalledTicks = 0;

      watchdogTimer = window.setInterval(() => {
        if (cancelled || video.paused || video.ended) {
          stalledTicks = 0;
          lastVideoTime = video.currentTime;
          return;
        }
        if (Math.abs(video.currentTime - lastVideoTime) < 0.05) {
          stalledTicks += 1;
          if (stalledTicks >= WATCHDOG_STALL_TICKS && watchdogRecoveries < MAX_WATCHDOG_RECOVERIES) {
            watchdogRecoveries += 1;
            stalledTicks = 0;
            setState((prev) => ({
              ...prev,
              statusKind: "loading",
              statusMessage: `Señal congelada · reconectando (${watchdogRecoveries}/${MAX_WATCHDOG_RECOVERIES})...`,
            }));
            if (hlsRef.current) {
              hlsRef.current.startLoad();
              video.play().catch(() => {});
            } else {
              void startPlayback(1, !tryProxy);
            }
          }
        } else {
          stalledTicks = 0;
          lastVideoTime = video.currentTime;
        }
      }, WATCHDOG_INTERVAL_MS);
    };

    const startPlayback = async (attempt: number, tryProxy: boolean) => {
      if (cancelled) return;
      cleanup();

      let mediaRecoveries = 0;
      let networkRecoveries = 0;

      const playUrl = tryProxy
        ? api.buildProxyUrl(playback.url, {
            referer: playback.referer,
            user_agent: playback.user_agent,
          })
        : playback.url;

      setState({
        statusKind: "loading",
        statusMessage:
          attempt === 0
            ? `Conectando a ${playback.title}...`
            : `Reintentando ${playback.title} (${tryProxy ? "vía proxy" : "conexión directa"})...`,
        activeMode: tryProxy ? "proxy" : "direct",
        levels: [],
        selectedLevel: -1,
      });

      const isHls = playback.url.toLowerCase().includes("m3u8");

      if (isHls) {
        const Hls = await loadHls();
        if (cancelled) return;

        if (Hls.isSupported()) {
          const hls = new Hls({
            enableWorker: true,
            lowLatencyMode: false,
            startFragPrefetch: true,
            maxBufferLength: 20,
            maxMaxBufferLength: 45,
            backBufferLength: 30,
            liveSyncDurationCount: 3,
            liveMaxLatencyDurationCount: 8,
            manifestLoadingTimeOut: 12000,
            manifestLoadingMaxRetry: 2,
            levelLoadingTimeOut: 12000,
            levelLoadingMaxRetry: 3,
            fragLoadingTimeOut: 15000,
            fragLoadingMaxRetry: 4,
            fragLoadingRetryDelay: 500,
            nudgeMaxRetry: 5,
          });
          hlsRef.current = hls;
          hls.loadSource(playUrl);
          hls.attachMedia(video);

          hls.on(Hls.Events.MANIFEST_PARSED, (_, data) => {
            if (cancelled) return;
            video.play().catch(() => {});
            startWatchdog(tryProxy);

            const seen = new Set<number>();
            const parsedLevels: QualityLevel[] = (data.levels || [])
              .map((lvl, idx) => ({
                index: idx,
                height: lvl.height || 0,
                label: lvl.height ? `${lvl.height}p` : `${Math.round((lvl.bitrate || 0) / 1000)}k`,
              }))
              .filter((lvl) => {
                if (!lvl.height) return true;
                if (seen.has(lvl.height)) return false;
                seen.add(lvl.height);
                return true;
              })
              .sort((a, b) => b.height - a.height);

            setState({
              statusKind: "playing",
              statusMessage: `En vivo · ${tryProxy ? "Proxy HTTP/2" : "Conexión directa"}`,
              activeMode: tryProxy ? "proxy" : "direct",
              levels: parsedLevels,
              selectedLevel: -1,
            });
          });

          hls.on(Hls.Events.ERROR, async (_, data) => {
            if (cancelled || !data.fatal) return;

            if (data.type === Hls.ErrorTypes.MEDIA_ERROR && mediaRecoveries < MAX_MEDIA_RECOVERIES) {
              mediaRecoveries += 1;
              setState((prev) => ({
                ...prev,
                statusKind: "loading",
                statusMessage: `Recuperando señal (${mediaRecoveries}/${MAX_MEDIA_RECOVERIES})...`,
              }));
              hls.recoverMediaError();
              return;
            }

            if (
              data.type === Hls.ErrorTypes.NETWORK_ERROR &&
              data.details !== "manifestLoadError" &&
              data.details !== "manifestLoadTimeOut" &&
              networkRecoveries < MAX_NETWORK_RECOVERIES
            ) {
              networkRecoveries += 1;
              setState((prev) => ({
                ...prev,
                statusKind: "loading",
                statusMessage: `Reconectando stream (${networkRecoveries}/${MAX_NETWORK_RECOVERIES})...`,
              }));
              hls.startLoad();
              return;
            }

            if (
              attempt === 0 &&
              (data.details === "manifestLoadError" || data.details === "manifestLoadTimeOut")
            ) {
              void startPlayback(1, !tryProxy);
              return;
            }

            stopWatchdog();

            let detail: string = data.details;
            const code = data.response?.code || 0;
            const rawText = (data.response?.text || "").trim();

            if (rawText) {
              try {
                const parsed = JSON.parse(rawText);
                detail = parsed.detail || `${data.details} (HTTP ${code})`;
              } catch {
                detail = `HTTP ${code}: ${rawText.slice(0, 120)}`;
              }
            } else {
              try {
                const probeUrl = api.buildProxyUrl(playback.url, {
                  referer: playback.referer,
                  user_agent: playback.user_agent,
                });
                const probe = await fetch(probeUrl);
                if (!probe.ok) {
                  const body = await probe.json().catch(() => ({}));
                  detail = body.detail || `HTTP ${probe.status} desde el proxy`;
                } else {
                  const txt = (await probe.text()).trim();
                  detail = txt.startsWith("#EXTM3U")
                    ? `El manifiesto respondió 200 pero falló al reproducir (${data.details})`
                    : `Respuesta no-HLS (${txt.slice(0, 80)})`;
                }
              } catch (err) {
                detail = `Error de red (${err instanceof Error ? err.message : "desconocido"})`;
              }
            }

            if (!cancelled) {
              setState((prev) => ({
                ...prev,
                statusKind: "error",
                statusMessage: `No se pudo reproducir: ${detail}`,
                activeMode: null,
              }));
            }
          });
          return;
        }
      }

      video.src = playUrl;
      video.play().catch(() => {});
      startWatchdog(tryProxy);
      setState({
        statusKind: "playing",
        statusMessage: `Reproduciendo · ${tryProxy ? "Proxy HTTP/2" : "Directo"}`,
        activeMode: tryProxy ? "proxy" : "direct",
        levels: [],
        selectedLevel: -1,
      });
    };

    void startPlayback(0, useProxy);
    return () => {
      cancelled = true;
      video.removeEventListener("volumechange", onVolumeChange);
      cleanup();
    };
  }, [playback, useProxy, videoRef]);

  return { ...state, setQualityLevel };
}
