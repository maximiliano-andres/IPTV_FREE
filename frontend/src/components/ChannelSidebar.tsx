import { memo } from "react";
import { Search, Sparkles, X } from "lucide-react";
import type { Channel } from "../types/iptv";

interface ChannelSidebarProps {
  channels: Channel[];
  total: number;
  groups: string[];
  query: string;
  selectedGroup: string;
  hdOnly: boolean;
  activeChannelId: number | null;
  onQueryChange: (val: string) => void;
  onGroupChange: (val: string) => void;
  onHdOnlyChange: (val: boolean) => void;
  onSelectChannel: (channel: Channel) => void;
}

function getQualityBadge(name: string): string | null {
  const low = name.toLowerCase();
  if (low.includes("2160p") || low.includes("4k")) return "4K";
  if (low.includes("1280p") || low.includes("1080p") || low.includes("fhd")) return "1080p";
  if (low.includes("720p")) return "720p";
  if (low.includes(" hd")) return "HD";
  return null;
}

function getInitials(name: string): string {
  return name
    .replace(/[^a-zA-Z0-9\s]/g, "")
    .trim()
    .split(/\s+/)
    .slice(0, 2)
    .map((w) => w[0]?.toUpperCase() || "")
    .join("") || "TV";
}

export const ChannelSidebar = memo(function ChannelSidebar({
  channels,
  total,
  groups,
  query,
  selectedGroup,
  hdOnly,
  activeChannelId,
  onQueryChange,
  onGroupChange,
  onHdOnlyChange,
  onSelectChannel,
}: ChannelSidebarProps) {
  return (
    <aside className="sidebar">
      <div className="sidebar-filters">
        <div className="search-box">
          <Search size={15} className="search-icon" />
          <input
            type="text"
            placeholder="Buscar canal, deporte o serie..."
            value={query}
            onChange={(e) => onQueryChange(e.target.value)}
          />
          {query && (
            <button
              type="button"
              className="clear-btn"
              onClick={() => onQueryChange("")}
              aria-label="Limpiar búsqueda"
            >
              <X size={14} />
            </button>
          )}
        </div>

        <div className="filter-row">
          <select
            className="glass-select grow"
            value={selectedGroup}
            onChange={(e) => onGroupChange(e.target.value)}
          >
            <option value="">Todas las categorías ({groups.length})</option>
            {groups.map((g) => (
              <option key={g} value={g}>
                {g}
              </option>
            ))}
          </select>

          <button
            type="button"
            className={`hd-pill ${hdOnly ? "active" : ""}`}
            onClick={() => onHdOnlyChange(!hdOnly)}
            title="Filtrar solo canales HD (720p / 1080p / 4K)"
          >
            <Sparkles size={13} />
            <span>HD</span>
          </button>
        </div>

        <div className="sidebar-meta">
          <span>{total} encontrados</span>
          <span>Mostrando {channels.length}</span>
        </div>
      </div>

      <ul className="channel-list">
        {channels.map((ch) => {
          const isActive = ch.id === activeChannelId;
          const badge = getQualityBadge(ch.name);

          return (
            <li
              key={`${ch.id}-${ch.url}`}
              className={`channel-card ${isActive ? "active" : ""}`}
              onClick={() => onSelectChannel(ch)}
            >
              <div className="channel-avatar">
                {ch.logo ? (
                  <img
                    src={ch.logo}
                    alt=""
                    loading="lazy"
                    onError={(e) => {
                      (e.currentTarget as HTMLImageElement).style.display = "none";
                    }}
                  />
                ) : null}
                <span className="avatar-fallback">{getInitials(ch.name)}</span>
              </div>

              <div className="channel-body">
                <div className="channel-title-row">
                  <span className="channel-title">{ch.name}</span>
                  {badge && <span className="quality-tag">{badge}</span>}
                </div>
                <span className="channel-cat">{ch.group || "Sin categoría"}</span>
              </div>

              {isActive && (
                <div className="eq-bars" aria-label="Reproduciendo">
                  <span />
                  <span />
                  <span />
                </div>
              )}
            </li>
          );
        })}

        {channels.length === 0 && (
          <li className="empty-list">No hay canales que coincidan con los filtros actuales.</li>
        )}
      </ul>
    </aside>
  );
});
