import { useCallback, useEffect, useRef, useState } from "react";
import { ChannelSidebar } from "./components/ChannelSidebar";
import { SeriesPanel } from "./components/SeriesPanel";
import { SourceToolbar } from "./components/SourceToolbar";
import { TopBar } from "./components/TopBar";
import { VideoStage } from "./components/VideoStage";
import { api } from "./services/api";
import type {
  ActiveTab,
  Channel,
  PlaybackRequest,
  PlaylistSource,
  SeriesDetails,
} from "./types/iptv";

export default function App() {
  const [activeTab, setActiveTab] = useState<ActiveTab>("sources");
  const [theaterMode, setTheaterMode] = useState(false);

  const [sources, setSources] = useState<PlaylistSource[]>([]);
  const [activeSourceId, setActiveSourceId] = useState("");
  const [loadingSource, setLoadingSource] = useState(false);

  const [channels, setChannels] = useState<Channel[]>([]);
  const [totalChannels, setTotalChannels] = useState(0);
  const [groups, setGroups] = useState<string[]>([]);
  const [isValidatingBg, setIsValidatingBg] = useState(false);

  const [query, setQuery] = useState("");
  const [selectedGroup, setSelectedGroup] = useState("");
  const [hdOnly, setHdOnly] = useState(false);

  const [activeChannelId, setActiveChannelId] = useState<number | null>(null);
  const [playback, setPlayback] = useState<PlaybackRequest | null>(null);
  const [useProxy, setUseProxy] = useState(true);
  const [globalNotice, setGlobalNotice] = useState("Conectando automáticamente...");

  const [seriesDetails, setSeriesDetails] = useState<SeriesDetails | null>(null);
  const xtreamCredsRef = useRef<{ server: string; username: string; password: string } | null>(
    null
  );
  const didMountFiltersRef = useRef(false);

  const refreshChannels = useCallback(
    async (opts?: { q?: string; group?: string; hdOnly?: boolean }) => {
      const data = await api.getChannels({
        q: opts?.q ?? query,
        group: opts?.group ?? selectedGroup,
        hdOnly: opts?.hdOnly ?? hdOnly,
      });
      setChannels(data.items);
      setTotalChannels(data.total);
      setGroups(data.groups);
      setIsValidatingBg(Boolean(data.validating));
    },
    [query, selectedGroup, hdOnly]
  );

  // Auto-conexión inicial al arrancar la app
  useEffect(() => {
    let active = true;
    (async () => {
      try {
        const srcResp = await api.getSources();
        if (!active) return;
        setSources(srcResp.sources);
        setActiveSourceId(srcResp.active_source_id);

        const current = srcResp.sources.find((s) => s.id === srcResp.active_source_id);
        setGlobalNotice(
          current
            ? `Conectado automáticamente a ${current.name}. Elige un canal para reproducir.`
            : "Elige una fuente o canal para comenzar."
        );
        await refreshChannels({ q: "", group: "", hdOnly: false });
      } catch (err) {
        if (active) {
          setGlobalNotice(err instanceof Error ? err.message : "Error cargando fuentes");
        }
      }
    })();
    return () => {
      active = false;
    };
  }, []);

  // Sincronización silenciosa mientras el validador interno filtra canales en segundo plano
  useEffect(() => {
    if (!isValidatingBg) return;
    const interval = setInterval(() => {
      refreshChannels().catch(() => {});
    }, 2000);
    return () => clearInterval(interval);
  }, [isValidatingBg, refreshChannels]);

  // Debounce de búsqueda y filtros (evita doble fetch en el montaje inicial)
  useEffect(() => {
    if (!didMountFiltersRef.current) {
      didMountFiltersRef.current = true;
      return;
    }
    const timer = setTimeout(() => {
      refreshChannels().catch(() => {});
    }, 180);
    return () => clearTimeout(timer);
  }, [query, selectedGroup, hdOnly, refreshChannels]);

  const handleSelectSource = async (sourceId: string, force = false) => {
    if (!sourceId) return;
    setLoadingSource(true);
    setGlobalNotice("Conectando a la fuente seleccionada...");
    try {
      const res = await api.selectSource(sourceId, force);
      setActiveSourceId(sourceId);
      setSelectedGroup("");
      setSeriesDetails(null);
      setGlobalNotice(`${res.message} (${res.total} canales)`);
      await refreshChannels({ q: query, group: "", hdOnly });
    } catch (err) {
      setGlobalNotice(err instanceof Error ? err.message : "No se pudo conectar");
    } finally {
      setLoadingSource(false);
    }
  };

  const handleCreateSource = async (name: string, url: string) => {
    setLoadingSource(true);
    setGlobalNotice(`Verificando y guardando "${name}"...`);
    try {
      const res = await api.createSource({ name, url });
      const srcResp = await api.getSources();
      setSources(srcResp.sources);
      setActiveSourceId(srcResp.active_source_id);
      setSelectedGroup("");
      setSeriesDetails(null);
      setActiveTab("sources");
      setGlobalNotice(`${res.message} (${res.total} canales)`);
      await refreshChannels({ q: "", group: "", hdOnly });
    } catch (err) {
      setGlobalNotice(err instanceof Error ? err.message : "Error guardando fuente");
    } finally {
      setLoadingSource(false);
    }
  };

  const handleDeleteSource = async (sourceId: string) => {
    try {
      await api.deleteSource(sourceId);
      const srcResp = await api.getSources();
      setSources(srcResp.sources);
      setActiveSourceId(srcResp.active_source_id);
      if (srcResp.active_source_id) {
        await handleSelectSource(srcResp.active_source_id, false);
      }
    } catch (err) {
      setGlobalNotice(err instanceof Error ? err.message : "No se pudo eliminar");
    }
  };

  const handleLoadUrl = async (url: string) => {
    setLoadingSource(true);
    try {
      const res = await api.loadPlaylistUrl(url);
      setSelectedGroup("");
      setSeriesDetails(null);
      setGlobalNotice(`${res.message} (${res.total} canales)`);
      await refreshChannels({ q: "", group: "", hdOnly });
    } catch (err) {
      setGlobalNotice(err instanceof Error ? err.message : "Error cargando URL");
    } finally {
      setLoadingSource(false);
    }
  };

  const handleUploadFile = async (file: File) => {
    setLoadingSource(true);
    try {
      const res = await api.uploadPlaylist(file);
      setSelectedGroup("");
      setSeriesDetails(null);
      setGlobalNotice(`${res.message} (${res.total} canales)`);
      await refreshChannels({ q: "", group: "", hdOnly });
    } catch (err) {
      setGlobalNotice(err instanceof Error ? err.message : "Error subiendo archivo");
    } finally {
      setLoadingSource(false);
    }
  };

  const handleLoadDemo = async () => {
    const res = await api.loadDemo();
    setSelectedGroup("");
    setSeriesDetails(null);
    setGlobalNotice(`${res.message} (${res.total} streams de prueba)`);
    await refreshChannels({ q: "", group: "", hdOnly: false });
  };

  const handleConnectXtream = async (creds: {
    server: string;
    username: string;
    password: string;
    content_type: "live" | "vod" | "series";
  }) => {
    if (!creds.server || !creds.username || !creds.password) {
      setGlobalNotice("Completa servidor, usuario y contraseña para Xtream.");
      return;
    }
    setLoadingSource(true);
    try {
      const res = await api.loadXtreamCatalog(creds);
      xtreamCredsRef.current = {
        server: creds.server,
        username: creds.username,
        password: creds.password,
      };
      setSelectedGroup("");
      setSeriesDetails(null);
      setGlobalNotice(`Xtream conectado (${res.total} elementos)`);
      await refreshChannels({ q: "", group: "", hdOnly: false });
    } catch (err) {
      setGlobalNotice(err instanceof Error ? err.message : "Error conectando a Xtream");
    } finally {
      setLoadingSource(false);
    }
  };

  const handleSelectChannel = useCallback(async (ch: Channel) => {
    setActiveChannelId(ch.id);

    if (ch.kind === "series" && xtreamCredsRef.current) {
      setGlobalNotice(`Cargando episodios de ${ch.name}...`);
      try {
        const details = await api.getXtreamSeries(ch.id, xtreamCredsRef.current);
        setSeriesDetails(details);
        setGlobalNotice(`Serie lista: ${details.title}`);
      } catch (err) {
        setGlobalNotice(err instanceof Error ? err.message : "No se pudieron cargar episodios");
      }
      return;
    }

    setSeriesDetails(null);
    setPlayback({
      title: ch.name,
      url: ch.url,
      referer: ch.referer,
      user_agent: ch.user_agent,
    });
  }, []);

  const stepChannel = useCallback(
    (delta: number) => {
      if (channels.length === 0) return;
      const idx = channels.findIndex((c) => c.id === activeChannelId);
      const nextIdx = idx < 0 ? 0 : (idx + delta + channels.length) % channels.length;
      void handleSelectChannel(channels[nextIdx]);
    },
    [channels, activeChannelId, handleSelectChannel]
  );

  // Atajos de teclado (Ley de Fitts: distancia D = 0)
  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      const tag = (e.target as HTMLElement | null)?.tagName;
      if (tag === "INPUT" || tag === "SELECT" || tag === "TEXTAREA") return;
      if (e.key === "t" || e.key === "T") {
        setTheaterMode((v) => !v);
      } else if (e.key === "[" || e.key === "PageUp") {
        e.preventDefault();
        stepChannel(-1);
      } else if (e.key === "]" || e.key === "PageDown") {
        e.preventDefault();
        stepChannel(1);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [stepChannel]);

  return (
    <div className="app-shell">
      <div className="ambient-aurora" aria-hidden="true" />

      <TopBar
        activeTab={activeTab}
        onTabChange={setActiveTab}
        theaterMode={theaterMode}
        onToggleTheater={() => setTheaterMode((v) => !v)}
        totalChannels={totalChannels}
      />

      <SourceToolbar
        activeTab={activeTab}
        sources={sources}
        activeSourceId={activeSourceId}
        loadingSource={loadingSource}
        onSelectSource={handleSelectSource}
        onCreateSource={handleCreateSource}
        onDeleteSource={handleDeleteSource}
        onLoadUrl={handleLoadUrl}
        onUploadFile={handleUploadFile}
        onLoadDemo={handleLoadDemo}
        onConnectXtream={handleConnectXtream}
      />

      <main className={`workspace ${theaterMode ? "theater" : ""}`}>
        {!theaterMode && (
          <ChannelSidebar
            channels={channels}
            total={totalChannels}
            groups={groups}
            query={query}
            selectedGroup={selectedGroup}
            hdOnly={hdOnly}
            activeChannelId={activeChannelId}
            onQueryChange={setQuery}
            onGroupChange={setSelectedGroup}
            onHdOnlyChange={setHdOnly}
            onSelectChannel={handleSelectChannel}
          />
        )}

        <section className="main-stage">
          <VideoStage
            playback={playback}
            useProxy={useProxy}
            onToggleProxy={setUseProxy}
            quickPicks={channels}
            onQuickPlay={handleSelectChannel}
            globalNotice={globalNotice}
            canStepChannel={channels.length > 0}
            onPrevChannel={() => stepChannel(-1)}
            onNextChannel={() => stepChannel(1)}
            theaterMode={theaterMode}
            onToggleTheater={() => setTheaterMode((v) => !v)}
          />

          <SeriesPanel
            series={seriesDetails}
            onPlayEpisode={(title, url) => setPlayback({ title, url })}
          />
        </section>
      </main>
    </div>
  );
}
