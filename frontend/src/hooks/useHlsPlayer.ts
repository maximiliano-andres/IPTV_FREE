import { useEffect, useRef, useState } from "react";
import type HlsType from "hls.js";
import { api } from "../services/api";
import type { PlaybackRequest, PlayerStatusKind } from "../types/iptv";

interface PlayerState {
  statusKind: PlayerStatusKind;
  statusMessage: string;
  activeMode: "proxy" | "direct" | null;
}

const MAX_MEDIA_RECOVERIES = 3;
const MAX_NETWORK_RECOVERIES = 2;

let cachedHlsCtor: typeof HlsType | null = null;
async function loadHls(): Promise<typeof HlsType> {
  if (!cachedHlsCtor) {
    const mod = await import("hls.js");
    cachedHlsCtor = mod.default;
  }
  return cachedHlsCtor;
}

export function useHlsPlayer(
  videoRef: React.RefObject<HTMLVideoElement | null>,
  playback: PlaybackRequest | null,
  useProxy: boolean
) {
  const hlsRef = useRef<HlsType | null>(null);
  const [state, setState] = useState<PlayerState>({
    statusKind: "idle",
    statusMessage: "Selecciona un canal de la barra lateral para comenzar.",
    activeMode: null,
  });

  useEffect(() => {
    const video = videoRef.current;
    if (!video || !playback) return;

    let cancelled = false;

    const cleanup = () => {
      if (hlsRef.current) {
        hlsRef.current.destroy();
        hlsRef.current = null;
      }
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

          hls.on(Hls.Events.MANIFEST_PARSED, () => {
            if (cancelled) return;
            video.play().catch(() => {});
            setState({
              statusKind: "playing",
              statusMessage: `En vivo · ${tryProxy ? "Proxy HTTP/2" : "Conexión directa"}`,
              activeMode: tryProxy ? "proxy" : "direct",
            });
          });

          hls.on(Hls.Events.ERROR, async (_, data) => {
            if (cancelled || !data.fatal) return;

            if (data.type === Hls.ErrorTypes.MEDIA_ERROR && mediaRecoveries < MAX_MEDIA_RECOVERIES) {
              mediaRecoveries += 1;
              setState({
                statusKind: "loading",
                statusMessage: `Recuperando señal (${mediaRecoveries}/${MAX_MEDIA_RECOVERIES})...`,
                activeMode: tryProxy ? "proxy" : "direct",
              });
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
              setState({
                statusKind: "loading",
                statusMessage: `Reconectando stream (${networkRecoveries}/${MAX_NETWORK_RECOVERIES})...`,
                activeMode: tryProxy ? "proxy" : "direct",
              });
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
              setState({
                statusKind: "error",
                statusMessage: `No se pudo reproducir: ${detail}`,
                activeMode: null,
              });
            }
          });
          return;
        }
      }

      video.src = playUrl;
      video.play().catch(() => {});
      setState({
        statusKind: "playing",
        statusMessage: `Reproduciendo · ${tryProxy ? "Proxy HTTP/2" : "Directo"}`,
        activeMode: tryProxy ? "proxy" : "direct",
      });
    };

    void startPlayback(0, useProxy);
    return () => {
      cancelled = true;
      cleanup();
    };
  }, [playback, useProxy, videoRef]);

  return state;
}
