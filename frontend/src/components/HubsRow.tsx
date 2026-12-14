import { useEffect, useState } from "react";
import { Globe, Radio, RefreshCw, Sparkles, Trash2, Trophy, Tv } from "lucide-react";
import type { PlaylistSource } from "../types/iptv";

interface HubsRowProps {
  sources: PlaylistSource[];
  activeSourceId: string;
  loadingSource: boolean;
  onSelectSource: (sourceId: string, force?: boolean) => void;
  onDeleteSource: (sourceId: string) => void;
  onLoadDemo: () => void;
}

const FEATURED_HUB_IDS = [
  "all_channels",
  "spa_hd_local",
  "deportes_hd_local",
  "iptv_series",
  "iptv_anim",
  "tdtchannels",
];

function getHubIcon(id: string) {
  if (id === "all_channels") return <Globe size={22} />;
  if (id.includes("deportes") || id.includes("sports")) return <Trophy size={22} />;
  if (id.includes("spa") || id.includes("tdt")) return <Tv size={22} />;
  if (id.includes("freetv") || id.includes("global")) return <Globe size={22} />;
  if (id.includes("series") || id.includes("anim")) return <Sparkles size={22} />;
  return <Radio size={22} />;
}

function getHubShortTitle(src: PlaylistSource): string {
  return src.name
    .replace(/^[^\p{L}\p{N}]+/u, "")
    .replace(/\s*\([^)]*\)/g, "")
    .trim();
}

export function HubsRow({
  sources,
  activeSourceId,
  loadingSource,
  onSelectSource,
  onDeleteSource,
  onLoadDemo,
}: HubsRowProps) {
  const featured = sources.filter((s) => FEATURED_HUB_IDS.includes(s.id) || s.custom).slice(0, 6);
  const hubs = featured.length > 0 ? featured : sources.slice(0, 6);
  const activeSource = sources.find((s) => s.id === activeSourceId);
  const [confirmDelete, setConfirmDelete] = useState(false);

  useEffect(() => {
    setConfirmDelete(false);
  }, [activeSourceId]);

  useEffect(() => {
    if (!confirmDelete) return;
    const t = window.setTimeout(() => setConfirmDelete(false), 4000);
    return () => window.clearTimeout(t);
  }, [confirmDelete]);

  const grouped = sources.reduce<Record<string, PlaylistSource[]>>((acc, src) => {
    const key = src.category || "Otras";
    if (!acc[key]) acc[key] = [];
    acc[key].push(src);
    return acc;
  }, {});

  return (
    <section className="hubs-section" aria-label="Fuentes destacadas">
      <div className="hubs-grid">
        {hubs.map((src) => {
          const isActive = src.id === activeSourceId;
          return (
            <button
              key={src.id}
              type="button"
              className={`hub-tile ${isActive ? "active" : ""}`}
              onClick={() => onSelectSource(src.id, false)}
              disabled={loadingSource}
            >
              <div className="hub-glow" aria-hidden="true" />
              <div className="hub-icon">{getHubIcon(src.id)}</div>
              <span className="hub-title">{getHubShortTitle(src)}</span>
              <span className="hub-cat">{src.category}</span>
            </button>
          );
        })}
      </div>

      <div className="hubs-utility-bar">
        <div className="hubs-select-wrap">
          <span className="toolbar-label">Explorar sección o país</span>
          <select
            className="glass-select source-select"
            value={activeSourceId}
            onChange={(e) => onSelectSource(e.target.value, false)}
            disabled={loadingSource}
          >
            {Object.entries(grouped).map(([category, items]) => (
              <optgroup key={category} label={category}>
                {items.map((src) => (
                  <option key={src.id} value={src.id}>
                    {src.name}
                  </option>
                ))}
              </optgroup>
            ))}
          </select>
        </div>

        <div className="hubs-actions">
          <button
            type="button"
            className="btn-glass"
            onClick={() => onSelectSource(activeSourceId, true)}
            disabled={!activeSourceId || loadingSource}
          >
            <RefreshCw size={14} className={loadingSource ? "spin" : ""} />
            <span>Actualizar</span>
          </button>

          <button type="button" className="btn-ghost" onClick={onLoadDemo}>
            <Sparkles size={14} />
            <span>Demo</span>
          </button>

          {activeSource?.custom && (
            <button
              type="button"
              className="btn-danger"
              onClick={() => {
                if (confirmDelete) {
                  setConfirmDelete(false);
                  onDeleteSource(activeSource.id);
                } else {
                  setConfirmDelete(true);
                }
              }}
              aria-label={confirmDelete ? "Confirmar eliminación de fuente" : "Eliminar fuente personalizada"}
            >
              <Trash2 size={14} />
              <span>{confirmDelete ? "¿Confirmar?" : "Eliminar"}</span>
            </button>
          )}
        </div>
      </div>
    </section>
  );
}
