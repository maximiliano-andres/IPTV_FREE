import { Globe, HelpCircle, Home, PlusCircle, Radio, Search, Sparkles, Tv, X } from "lucide-react";
import type { ActiveTab } from "../types/iptv";

interface TopBarProps {
  activeTab: ActiveTab;
  onTabChange: (tab: ActiveTab) => void;
  totalChannels: number;
  query: string;
  onQueryChange: (val: string) => void;
  hdOnly: boolean;
  onHdOnlyChange: (val: boolean) => void;
  spanishOnly: boolean;
  onSpanishOnlyChange: (val: boolean) => void;
  onOpenShortcuts: () => void;
}

export function TopBar({
  activeTab,
  onTabChange,
  totalChannels,
  query,
  onQueryChange,
  hdOnly,
  onHdOnlyChange,
  spanishOnly,
  onSpanishOnlyChange,
  onOpenShortcuts,
}: TopBarProps) {
  return (
    <header className="dplus-header">
      <div className="dplus-header-left">
        <button
          type="button"
          className="brand-link"
          onClick={() => {
            onTabChange("sources");
            onQueryChange("");
          }}
        >
          <div className="brand-icon">
            <Tv size={19} />
          </div>
          <div className="brand-text">
            <h1>IPTV Studio</h1>
            <span className="brand-sub">{totalChannels} señales activas</span>
          </div>
        </button>

        <nav className="dplus-nav" aria-label="Navegación principal">
          <button
            type="button"
            className={`dplus-nav-item ${activeTab === "sources" ? "active" : ""}`}
            onClick={() => onTabChange("sources")}
          >
            <Home size={16} />
            <span>Inicio</span>
          </button>
          <button
            type="button"
            className={`dplus-nav-item ${activeTab === "m3u" ? "active" : ""}`}
            onClick={() => onTabChange("m3u")}
          >
            <PlusCircle size={16} />
            <span>Agregar M3U</span>
          </button>
          <button
            type="button"
            className={`dplus-nav-item ${activeTab === "xtream" ? "active" : ""}`}
            onClick={() => onTabChange("xtream")}
          >
            <Radio size={16} />
            <span>Xtream</span>
          </button>
        </nav>
      </div>

      <div className="dplus-header-right">
        <div className="dplus-search">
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
              <X size={15} />
            </button>
          )}
        </div>

        <button
          type="button"
          className={`hd-pill ${spanishOnly ? "active" : ""}`}
          onClick={() => onSpanishOnlyChange(!spanishOnly)}
          title="Mostrar solo canales en Español"
        >
          <Globe size={14} />
          <span>ES</span>
        </button>

        <button
          type="button"
          className={`hd-pill ${hdOnly ? "active" : ""}`}
          onClick={() => onHdOnlyChange(!hdOnly)}
          title="Filtrar solo canales HD (720p / 1080p / 4K)"
        >
          <Sparkles size={14} />
          <span>HD</span>
        </button>

        <button
          type="button"
          className="btn-icon-sq"
          onClick={onOpenShortcuts}
          title="Atajos de teclado (tecla ?)"
          aria-label="Ver atajos de teclado"
        >
          <HelpCircle size={17} />
        </button>
      </div>
    </header>
  );
}
