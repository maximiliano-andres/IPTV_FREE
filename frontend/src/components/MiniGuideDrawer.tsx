import { useMemo, useState } from "react";
import { ListVideo, Search, Star, X } from "lucide-react";
import type { Channel } from "../types/iptv";

interface MiniGuideDrawerProps {
  open: boolean;
  channels: Channel[];
  favorites: Channel[];
  activeUrl: string | null;
  favoriteUrls: Set<string>;
  onClose: () => void;
  onSelectChannel: (channel: Channel) => void;
}

export function MiniGuideDrawer({
  open,
  channels,
  favorites,
  activeUrl,
  favoriteUrls,
  onClose,
  onSelectChannel,
}: MiniGuideDrawerProps) {
  const [filter, setFilter] = useState("");
  const [onlyFavs, setOnlyFavs] = useState(false);

  const visible = useMemo(() => {
    const base = onlyFavs ? favorites : channels;
    const needle = filter.trim().toLowerCase();
    if (!needle) return base.slice(0, 120);
    return base
      .filter(
        (c) =>
          c.name.toLowerCase().includes(needle) ||
          (c.group || "").toLowerCase().includes(needle) ||
          (c.language || "").toLowerCase().includes(needle)
      )
      .slice(0, 120);
  }, [channels, favorites, filter, onlyFavs]);

  if (!open) return null;

  return (
    <div className="drawer-backdrop" onClick={onClose}>
      <aside
        className="mini-guide-drawer"
        onClick={(e) => e.stopPropagation()}
        aria-label="Guía rápida de canales"
      >
        <div className="drawer-header">
          <div className="drawer-title">
            <ListVideo size={18} />
            <h3>Guía rápida</h3>
          </div>
          <button
            type="button"
            className="btn-icon-sq"
            onClick={onClose}
            aria-label="Cerrar guía rápida"
          >
            <X size={16} />
          </button>
        </div>

        <div className="drawer-controls">
          <div className="drawer-search">
            <Search size={14} className="search-icon" />
            <input
              type="text"
              placeholder="Filtrar canal o idioma..."
              value={filter}
              onChange={(e) => setFilter(e.target.value)}
              autoFocus
            />
          </div>

          <button
            type="button"
            className={`hd-pill ${onlyFavs ? "active" : ""}`}
            onClick={() => setOnlyFavs((v) => !v)}
            title="Ver solo favoritos"
          >
            <Star size={14} fill={onlyFavs ? "currentColor" : "none"} />
            <span>Favs</span>
          </button>
        </div>

        <ul className="drawer-list">
          {visible.map((ch) => {
            const isActive = Boolean(activeUrl && ch.url === activeUrl);
            return (
              <li key={`${ch.id}-${ch.url}`}>
                <button
                  type="button"
                  className={`drawer-item ${isActive ? "active" : ""}`}
                  onClick={() => {
                    onSelectChannel(ch);
                  }}
                >
                  <div className="drawer-item-info">
                    <span className="drawer-item-name">{ch.name}</span>
                    <span className="drawer-item-sub">
                      {ch.group || "En vivo"}
                      {ch.language ? ` · ${ch.language}` : ""}
                    </span>
                  </div>
                  {favoriteUrls.has(ch.url) && (
                    <Star size={13} className="drawer-star" fill="currentColor" />
                  )}
                </button>
              </li>
            );
          })}
          {visible.length === 0 && (
            <li className="drawer-empty">Sin canales que coincidan.</li>
          )}
        </ul>
      </aside>
    </div>
  );
}
