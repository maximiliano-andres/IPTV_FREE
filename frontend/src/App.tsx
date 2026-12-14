import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { CategoryRail, DisneyChannelCard, SkeletonRail } from "./components/CategoryRail";
import { HubsRow } from "./components/HubsRow";
import { MiniGuideDrawer } from "./components/MiniGuideDrawer";
import { SeriesPanel } from "./components/SeriesPanel";
import { ShortcutsModal } from "./components/ShortcutsModal";
import { SourceToolbar } from "./components/SourceToolbar";
import { TopBar } from "./components/TopBar";
import { VideoStage } from "./components/VideoStage";
import { useUserLibrary } from "./hooks/useUserLibrary";
import { api } from "./services/api";
import type {
  ActiveTab,
  Channel,
  LanguageOption,
  PlaybackRequest,
  PlaylistSource,
  SeriesDetails,
} from "./types/iptv";

export default function App() {
  const [activeTab, setActiveTab] = useState<ActiveTab>("sources");
  const [theaterMode, setTheaterMode] = useState(false);
  const [guideOpen, setGuideOpen] = useState(false);
  const [shortcutsOpen, setShortcutsOpen] = useState(false);
  const [sleepEndsAt, setSleepEndsAt] = useState<number | null>(null);
  const [sleepSecondsLeft, setSleepSecondsLeft] = useState<number | null>(null);

  const [sources, setSources] = useState<PlaylistSource[]>([]);
  const [activeSourceId, setActiveSourceId] = useState("");
  const [loadingSource, setLoadingSource] = useState(false);

  const [channels, setChannels] = useState<Channel[]>([]);
  const [totalChannels, setTotalChannels] = useState(0);
  const [groups, setGroups] = useState<string[]>([]);
  const [languages, setLanguages] = useState<LanguageOption[]>([]);
  const [isValidatingBg, setIsValidatingBg] = useState(false);

  const [query, setQuery] = useState("");
  const [selectedGroup, setSelectedGroup] = useState("");
  const [hdOnly, setHdOnly] = useState(false);
  const [selectedLang, setSelectedLang] = useState("");

  const [activeChannelId, setActiveChannelId] = useState<number | null>(null);
  const [playback, setPlayback] = useState<PlaybackRequest | null>(null);
  const [useProxy, setUseProxy] = useState(true);
  const [globalNotice, setGlobalNotice] = useState("Conectando automáticamente...");
  const [toast, setToast] = useState<string | null>(null);
  const toastTimerRef = useRef<number | null>(null);
  const { favorites, recents, favoriteUrls, toggleFavorite, recordRecent } = useUserLibrary();

  const [seriesDetails, setSeriesDetails] = useState<SeriesDetails | null>(null);
  const xtreamCredsRef = useRef<{ server: string; username: string; password: string } | null>(
    null
  );
  const didMountFiltersRef = useRef(false);
  const skipNextFilterFetchRef = useRef(false);

  const showToast = useCallback((message: string) => {
    setToast(message);
    if (toastTimerRef.current) window.clearTimeout(toastTimerRef.current);
    toastTimerRef.current = window.setTimeout(() => setToast(null), 2600);
  }, []);

  const handleToggleFavorite = useCallback(
    (ch: Channel) => {
      const wasFav = favoriteUrls.has(ch.url);
      toggleFavorite(ch);
      showToast(wasFav ? `Quitado de favoritos: ${ch.name}` : `⭐ Agregado a favoritos: ${ch.name}`);
    },
    [favoriteUrls, toggleFavorite, showToast]
  );

  const refreshChannels = useCallback(
    async (opts?: { q?: string; group?: string; hdOnly?: boolean; lang?: string }) => {
      const data = await api.getChannels({
        q: opts?.q ?? query,
        group: opts?.group ?? selectedGroup,
        hdOnly: opts?.hdOnly ?? hdOnly,
        lang: opts?.lang ?? selectedLang,
        limit: 500,
      });
      setChannels(data.items);
      setTotalChannels(data.total);
      setGroups(data.groups);
      setLanguages(data.languages || []);
      setIsValidatingBg(Boolean(data.validating));
    },
    [query, selectedGroup, hdOnly, selectedLang]
  );

  // Auto-conexión inicial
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
            ? `Conectado a ${current.name}. Elige un canal para reproducir.`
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

  // Sincronización rápida inicial (650 ms) y luego cada 1.8 s mientras valida en background
  useEffect(() => {
    if (!isValidatingBg) return;
    const firstTick = setTimeout(() => {
      refreshChannels().catch(() => {});
    }, 650);
    const interval = setInterval(() => {
      refreshChannels().catch(() => {});
    }, 1800);
    return () => {
      clearTimeout(firstTick);
      clearInterval(interval);
    };
  }, [isValidatingBg, refreshChannels]);

  // Debounce de búsqueda y filtros (evita doble fetch al cambiar fuente)
  useEffect(() => {
    if (!didMountFiltersRef.current) {
      didMountFiltersRef.current = true;
      return;
    }
    if (skipNextFilterFetchRef.current) {
      skipNextFilterFetchRef.current = false;
      return;
    }
    const timer = setTimeout(() => {
      refreshChannels().catch(() => {});
    }, 180);
    return () => clearTimeout(timer);
  }, [query, selectedGroup, hdOnly, selectedLang, refreshChannels]);

  const handleSelectSource = async (sourceId: string, force = false) => {
    if (!sourceId) return;
    setLoadingSource(true);
    setGlobalNotice("Conectando a la fuente seleccionada...");
    try {
      const res = await api.selectSource(sourceId, force);
      setActiveSourceId(sourceId);
      if (selectedGroup !== "") {
        skipNextFilterFetchRef.current = true;
        setSelectedGroup("");
      }
      setSeriesDetails(null);
      const msg = res.total > 0 ? `${res.message} (${res.total} canales)` : `${res.message} · preparando canales...`;
      setGlobalNotice(msg);
      showToast(msg);
      await refreshChannels({ q: query, group: "", hdOnly });
    } catch (err) {
      const msg = err instanceof Error ? err.message : "No se pudo conectar";
      setGlobalNotice(msg);
      showToast(msg);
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
      setActiveTab("sources");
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
      setActiveTab("sources");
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
      setActiveTab("sources");
      setGlobalNotice(`Xtream conectado (${res.total} elementos)`);
      await refreshChannels({ q: "", group: "", hdOnly: false });
    } catch (err) {
      setGlobalNotice(err instanceof Error ? err.message : "Error conectando a Xtream");
    } finally {
      setLoadingSource(false);
    }
  };

  const handleSelectChannel = useCallback(
    async (ch: Channel) => {
      setActiveChannelId(ch.id);

      if (ch.kind === "series" && xtreamCredsRef.current) {
        setGlobalNotice(`Cargando episodios de ${ch.name}...`);
        try {
          const details = await api.getXtreamSeries(ch.id, xtreamCredsRef.current);
          setSeriesDetails(details);
          setGlobalNotice(`Serie lista: ${details.title}`);
          window.scrollTo({ top: 0, behavior: "smooth" });
        } catch (err) {
          setGlobalNotice(err instanceof Error ? err.message : "No se pudieron cargar episodios");
        }
        return;
      }

      setSeriesDetails(null);
      recordRecent(ch);
      setPlayback({
        title: ch.name,
        url: ch.url,
        backup_urls: ch.backup_urls,
        referer: ch.referer,
        user_agent: ch.user_agent,
      });
      window.scrollTo({ top: 0, behavior: "smooth" });
    },
    [recordRecent]
  );

  const stepChannel = useCallback(
    (delta: number) => {
      if (channels.length === 0) return;
      const idx = playback?.url
        ? channels.findIndex((c) => c.url === playback.url)
        : channels.findIndex((c) => c.id === activeChannelId);
      const nextIdx = idx < 0 ? 0 : (idx + delta + channels.length) % channels.length;
      void handleSelectChannel(channels[nextIdx]);
    },
    [channels, playback?.url, activeChannelId, handleSelectChannel]
  );

  const handleSetSleepTimer = useCallback(
    (minutes: number) => {
      if (minutes <= 0) {
        setSleepEndsAt(null);
        setSleepSecondsLeft(null);
        showToast("Temporizador cancelado");
        return;
      }
      const target = Date.now() + minutes * 60 * 1000;
      setSleepEndsAt(target);
      setSleepSecondsLeft(minutes * 60);
      showToast(`Temporizador activado: apagado en ${minutes} min`);
    },
    [showToast]
  );

  useEffect(() => {
    if (!sleepEndsAt) return;
    const id = window.setInterval(() => {
      const remaining = Math.max(0, Math.ceil((sleepEndsAt - Date.now()) / 1000));
      if (remaining <= 0) {
        setSleepEndsAt(null);
        setSleepSecondsLeft(null);
        setPlayback(null);
        setActiveChannelId(null);
        setTheaterMode(false);
        showToast("⏱ Temporizador finalizado · reproducción detenida");
      } else {
        setSleepSecondsLeft(remaining);
      }
    }, 1000);
    return () => window.clearInterval(id);
  }, [sleepEndsAt, showToast]);

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        setGuideOpen(false);
        setShortcutsOpen(false);
        return;
      }
      const tag = (e.target as HTMLElement | null)?.tagName;
      if (tag === "INPUT" || tag === "SELECT" || tag === "TEXTAREA") return;
      if (e.key === "t" || e.key === "T") {
        setTheaterMode((v) => !v);
      } else if (e.key === "g" || e.key === "G") {
        setGuideOpen((v) => !v);
      } else if (e.key === "?") {
        setShortcutsOpen((v) => !v);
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

  // Agrupar canales en carriles horizontales estilo Disney+
  const categoryRails = useMemo(() => {
    const map = new Map<string, Channel[]>();
    for (const ch of channels) {
      const key = ch.group || "Destacados";
      const list = map.get(key);
      if (list) list.push(ch);
      else map.set(key, [ch]);
    }
    return Array.from(map.entries()).sort((a, b) => b[1].length - a[1].length);
  }, [channels]);

  const showGridMode = Boolean(query.trim() || selectedGroup || categoryRails.length <= 1);

  return (
    <div className="dplus-shell">
      <a href="#main-content" className="skip-link">
        Saltar al contenido principal
      </a>
      <div className="ambient-aurora" aria-hidden="true" />

      <TopBar
        activeTab={activeTab}
        onTabChange={setActiveTab}
        totalChannels={totalChannels}
        query={query}
        onQueryChange={setQuery}
        hdOnly={hdOnly}
        onHdOnlyChange={setHdOnly}
        languages={languages}
        selectedLang={selectedLang}
        onLangChange={setSelectedLang}
        onOpenShortcuts={() => setShortcutsOpen(true)}
      />

      {activeTab !== "sources" && (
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
      )}

      <main id="main-content" className={`dplus-main ${theaterMode ? "theater" : ""}`}>
        <VideoStage
          playback={playback}
          useProxy={useProxy}
          onToggleProxy={setUseProxy}
          featuredChannels={channels}
          lastWatched={recents[0] || null}
          onPlayChannel={handleSelectChannel}
          onStopPlayback={() => {
            setPlayback(null);
            setActiveChannelId(null);
            setTheaterMode(false);
            setSleepEndsAt(null);
            setSleepSecondsLeft(null);
          }}
          globalNotice={globalNotice}
          canStepChannel={channels.length > 0}
          onPrevChannel={() => stepChannel(-1)}
          onNextChannel={() => stepChannel(1)}
          theaterMode={theaterMode}
          onToggleTheater={() => setTheaterMode((v) => !v)}
          onOpenGuide={() => setGuideOpen(true)}
          sleepSecondsLeft={sleepSecondsLeft}
          onSetSleepTimer={handleSetSleepTimer}
        />

        <SeriesPanel
          series={seriesDetails}
          onPlayEpisode={(title, url) => {
            setPlayback({ title, url });
            window.scrollTo({ top: 0, behavior: "smooth" });
          }}
        />

        {!theaterMode && (
          <>
            <HubsRow
              sources={sources}
              activeSourceId={activeSourceId}
              loadingSource={loadingSource}
              onSelectSource={handleSelectSource}
              onDeleteSource={handleDeleteSource}
              onLoadDemo={handleLoadDemo}
            />

            {groups.length > 1 && (
              <div className="category-pills-bar" role="tablist" aria-label="Filtrar categoría">
                <button
                  type="button"
                  className={`cat-pill ${selectedGroup === "" ? "active" : ""}`}
                  onClick={() => setSelectedGroup("")}
                >
                  Todas
                </button>
                {groups.slice(0, 14).map((g) => (
                  <button
                    key={g}
                    type="button"
                    className={`cat-pill ${selectedGroup === g ? "active" : ""}`}
                    onClick={() => setSelectedGroup(selectedGroup === g ? "" : g)}
                  >
                    {g}
                  </button>
                ))}
              </div>
            )}

            {!query.trim() && !selectedGroup && favorites.length > 0 && (
              <CategoryRail
                title="⭐ Mis Favoritos"
                channels={favorites}
                activeChannelUrl={playback?.url || null}
                favoriteUrls={favoriteUrls}
                onSelectChannel={handleSelectChannel}
                onToggleFavorite={handleToggleFavorite}
              />
            )}

            {!query.trim() && !selectedGroup && recents.length > 0 && (
              <CategoryRail
                title="🕒 Vistos recientemente"
                channels={recents}
                activeChannelUrl={playback?.url || null}
                favoriteUrls={favoriteUrls}
                onSelectChannel={handleSelectChannel}
                onToggleFavorite={handleToggleFavorite}
              />
            )}

            {loadingSource || (isValidatingBg && channels.length === 0) ? (
              <div className="rails-stack">
                <SkeletonRail title="Cargando canales verificados" />
                <SkeletonRail title="Preparando categorías" />
              </div>
            ) : channels.length === 0 ? (
              <div className="dplus-empty">
                No hay canales disponibles con los filtros actuales.
              </div>
            ) : showGridMode ? (
              <section className="grid-section">
                <div className="rail-header">
                  <div className="rail-title-wrap">
                    <h2>
                      {query.trim()
                        ? `Resultados para "${query.trim()}"`
                        : selectedGroup || "Canales disponibles"}
                    </h2>
                    <span className="rail-count">{channels.length}</span>
                  </div>
                </div>
                <div className="dplus-grid">
                  {channels.map((ch) => (
                    <DisneyChannelCard
                      key={`${ch.id}-${ch.url}`}
                      channel={ch}
                      isActive={Boolean(playback?.url && ch.url === playback.url)}
                      isFavorite={favoriteUrls.has(ch.url)}
                      onSelect={handleSelectChannel}
                      onToggleFavorite={handleToggleFavorite}
                    />
                  ))}
                </div>
              </section>
            ) : (
              <div className="rails-stack">
                {categoryRails.map(([groupName, groupChannels]) => (
                  <CategoryRail
                    key={groupName}
                    title={groupName}
                    channels={groupChannels}
                    activeChannelUrl={playback?.url || null}
                    favoriteUrls={favoriteUrls}
                    onSelectChannel={handleSelectChannel}
                    onToggleFavorite={handleToggleFavorite}
                  />
                ))}
              </div>
            )}
          </>
        )}
      </main>

      <MiniGuideDrawer
        open={guideOpen}
        channels={channels}
        favorites={favorites}
        activeUrl={playback?.url || null}
        favoriteUrls={favoriteUrls}
        onClose={() => setGuideOpen(false)}
        onSelectChannel={handleSelectChannel}
      />

      <ShortcutsModal open={shortcutsOpen} onClose={() => setShortcutsOpen(false)} />

      {toast && (
        <div className="dplus-toast" role="status" aria-live="polite">
          {toast}
        </div>
      )}
    </div>
  );
}
