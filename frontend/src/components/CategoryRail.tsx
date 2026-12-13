import { memo, useEffect, useRef, useState } from "react";
import { ChevronLeft, ChevronRight, Play, Star } from "lucide-react";
import type { Channel } from "../types/iptv";

const RAIL_PAGE_SIZE = 24;

export function SkeletonRail({ title = "Cargando canales..." }: { title?: string }) {
  return (
    <section className="rail-section" aria-busy="true" aria-label={title}>
      <div className="rail-header">
        <div className="rail-title-wrap">
          <div className="skeleton-title" />
        </div>
      </div>
      <div className="rail-track">
        {Array.from({ length: 6 }).map((_, idx) => (
          <div key={idx} className="skeleton-card">
            <div className="skeleton-media" />
            <div className="skeleton-lines">
              <div className="skeleton-line" />
              <div className="skeleton-line short" />
            </div>
          </div>
        ))}
      </div>
    </section>
  );
}

interface ChannelCardProps {
  channel: Channel;
  isActive: boolean;
  isFavorite: boolean;
  onSelect: (channel: Channel) => void;
  onToggleFavorite: (channel: Channel) => void;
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
  return (
    name
      .replace(/[^a-zA-Z0-9\s]/g, "")
      .trim()
      .split(/\s+/)
      .slice(0, 2)
      .map((w) => w[0]?.toUpperCase() || "")
      .join("") || "TV"
  );
}

export const DisneyChannelCard = memo(function DisneyChannelCard({
  channel,
  isActive,
  isFavorite,
  onSelect,
  onToggleFavorite,
}: ChannelCardProps) {
  const badge = getQualityBadge(channel.name);

  return (
    <div
      role="button"
      tabIndex={0}
      className={`dplus-card ${isActive ? "active" : ""}`}
      onClick={() => onSelect(channel)}
      onKeyDown={(e) => {
        if (e.key === "Enter" || e.key === " ") {
          e.preventDefault();
          onSelect(channel);
        }
      }}
    >
      <div className="dplus-card-media">
        {channel.logo ? (
          <img
            src={channel.logo}
            alt={channel.name}
            loading="lazy"
            onError={(e) => {
              (e.currentTarget as HTMLImageElement).style.display = "none";
            }}
          />
        ) : null}
        <span className="dplus-monogram">{getInitials(channel.name)}</span>

        {channel.url && (
          <button
            type="button"
            className={`dplus-fav-btn ${isFavorite ? "active" : ""}`}
            onClick={(e) => {
              e.stopPropagation();
              onToggleFavorite(channel);
            }}
            title={isFavorite ? "Quitar de favoritos" : "Agregar a favoritos"}
            aria-label={isFavorite ? "Quitar de favoritos" : "Agregar a favoritos"}
          >
            <Star size={14} fill={isFavorite ? "currentColor" : "none"} />
          </button>
        )}

        {badge && <span className="dplus-quality">{badge}</span>}

        {isActive ? (
          <span className="dplus-live-badge" aria-label="Reproduciendo">
            <span className="eq-bars">
              <span />
              <span />
              <span />
            </span>
          </span>
        ) : (
          <span className="dplus-play-hover" aria-hidden="true">
            <Play size={18} fill="currentColor" />
          </span>
        )}
      </div>

      <div className="dplus-card-meta">
        <span className="dplus-card-title">{channel.name}</span>
        <div className="dplus-card-footer">
          <span className="dplus-card-sub">{channel.group || "En vivo"}</span>
          {channel.language && (
            <span
              className={`dplus-lang-badge ${channel.language_code === "es" ? "is-es" : ""}`}
              title={`Idioma detectado: ${channel.language}`}
            >
              {channel.language}
            </span>
          )}
        </div>
      </div>
    </div>
  );
});

interface CategoryRailProps {
  title: string;
  channels: Channel[];
  activeChannelUrl: string | null;
  favoriteUrls: Set<string>;
  onSelectChannel: (channel: Channel) => void;
  onToggleFavorite: (channel: Channel) => void;
}

export const CategoryRail = memo(function CategoryRail({
  title,
  channels,
  activeChannelUrl,
  favoriteUrls,
  onSelectChannel,
  onToggleFavorite,
}: CategoryRailProps) {
  const scrollerRef = useRef<HTMLDivElement | null>(null);
  const [visibleCount, setVisibleCount] = useState(RAIL_PAGE_SIZE);
  const firstChannelUrl = channels[0]?.url || "";

  useEffect(() => {
    setVisibleCount(RAIL_PAGE_SIZE);
    if (scrollerRef.current) scrollerRef.current.scrollLeft = 0;
  }, [title, firstChannelUrl]);

  const visibleChannels = channels.slice(0, visibleCount);
  const hasMore = visibleCount < channels.length;

  const expandMore = () => {
    setVisibleCount((prev) => Math.min(channels.length, prev + RAIL_PAGE_SIZE));
  };

  const scrollBy = (direction: number) => {
    const el = scrollerRef.current;
    if (!el) return;
    if (direction > 0 && hasMore) expandMore();
    el.scrollBy({ left: direction * Math.max(el.clientWidth * 0.8, 520), behavior: "smooth" });
  };

  const handleScroll = () => {
    if (!hasMore) return;
    const el = scrollerRef.current;
    if (!el) return;
    if (el.scrollLeft + el.clientWidth >= el.scrollWidth - 360) {
      expandMore();
    }
  };

  return (
    <section className="rail-section">
      <div className="rail-header">
        <div className="rail-title-wrap">
          <h2>{title}</h2>
          <span className="rail-count">{channels.length}</span>
        </div>

        <div className="rail-nav">
          <button
            type="button"
            className="btn-icon-sq rail-arrow"
            onClick={() => scrollBy(-1)}
            aria-label={`Desplazar ${title} a la izquierda`}
          >
            <ChevronLeft size={18} />
          </button>
          <button
            type="button"
            className="btn-icon-sq rail-arrow"
            onClick={() => scrollBy(1)}
            aria-label={`Desplazar ${title} a la derecha`}
          >
            <ChevronRight size={18} />
          </button>
        </div>
      </div>

      <div className="rail-track-wrap">
        <div ref={scrollerRef} className="rail-track" onScroll={handleScroll}>
          {visibleChannels.map((ch) => (
            <DisneyChannelCard
              key={`${ch.id}-${ch.url}`}
              channel={ch}
              isActive={Boolean(activeChannelUrl && ch.url === activeChannelUrl)}
              isFavorite={favoriteUrls.has(ch.url)}
              onSelect={onSelectChannel}
              onToggleFavorite={onToggleFavorite}
            />
          ))}
          {hasMore && (
            <button type="button" className="dplus-more-card" onClick={expandMore}>
              <span>+{channels.length - visibleCount} más</span>
            </button>
          )}
        </div>
      </div>
    </section>
  );
});
