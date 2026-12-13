import { useState } from "react";
import { Film, Play } from "lucide-react";
import type { SeriesDetails } from "../types/iptv";

interface SeriesPanelProps {
  series: SeriesDetails | null;
  onPlayEpisode: (title: string, url: string) => void;
}

export function SeriesPanel({ series, onPlayEpisode }: SeriesPanelProps) {
  const seasons = series ? Object.keys(series.seasons || {}) : [];
  const [selectedSeason, setSelectedSeason] = useState<string>("");

  if (!series) return null;

  const currentSeason = selectedSeason && series.seasons[selectedSeason] ? selectedSeason : seasons[0] || "";
  const episodes = series.seasons[currentSeason] || [];

  return (
    <section className="series-card">
      <div className="series-head">
        <div className="series-title-group">
          <Film size={18} />
          <h3>{series.title}</h3>
        </div>

        <div className="season-pills">
          {seasons.map((s) => (
            <button
              key={s}
              type="button"
              className={`season-pill ${s === currentSeason ? "active" : ""}`}
              onClick={() => setSelectedSeason(s)}
            >
              Temp {s}
            </button>
          ))}
        </div>
      </div>

      {series.plot && <p className="series-plot">{series.plot}</p>}

      <div className="episodes-grid">
        {episodes.map((ep) => (
          <button
            key={`${ep.id}-${ep.episode_num}`}
            type="button"
            className="episode-card"
            onClick={() => onPlayEpisode(`${series.title} — ${ep.title}`, ep.url)}
          >
            <Play size={14} className="ep-play" />
            <span className="ep-num">E{ep.episode_num || "?"}</span>
            <span className="ep-title">{ep.title}</span>
          </button>
        ))}
      </div>
    </section>
  );
}
