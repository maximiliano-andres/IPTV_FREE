import { Layers, Maximize2, Minimize2, PlusCircle, Radio, Tv } from "lucide-react";
import type { ActiveTab } from "../types/iptv";

interface TopBarProps {
  activeTab: ActiveTab;
  onTabChange: (tab: ActiveTab) => void;
  theaterMode: boolean;
  onToggleTheater: () => void;
  totalChannels: number;
}

export function TopBar({
  activeTab,
  onTabChange,
  theaterMode,
  onToggleTheater,
  totalChannels,
}: TopBarProps) {
  return (
    <header className="topbar">
      <div className="brand">
        <div className="brand-icon">
          <Tv size={18} />
        </div>
        <div className="brand-text">
          <h1>IPTV Studio</h1>
          <span className="brand-sub">React · Rust SWC · Hexagonal</span>
        </div>
        <span className="live-pill">
          <span className="live-dot" />
          {totalChannels} canales
        </span>
      </div>

      <nav className="segmented-tabs" aria-label="Modos de fuente">
        <button
          type="button"
          className={`seg-btn ${activeTab === "sources" ? "active" : ""}`}
          onClick={() => onTabChange("sources")}
        >
          <Layers size={15} />
          <span>Listas</span>
        </button>
        <button
          type="button"
          className={`seg-btn ${activeTab === "m3u" ? "active" : ""}`}
          onClick={() => onTabChange("m3u")}
        >
          <PlusCircle size={15} />
          <span>Agregar M3U</span>
        </button>
        <button
          type="button"
          className={`seg-btn ${activeTab === "xtream" ? "active" : ""}`}
          onClick={() => onTabChange("xtream")}
        >
          <Radio size={15} />
          <span>Xtream</span>
        </button>
      </nav>

      <div className="topbar-actions">
        <button
          type="button"
          className={`icon-pill ${theaterMode ? "active" : ""}`}
          onClick={onToggleTheater}
          title={theaterMode ? "Salir de modo cine" : "Modo cine (ocultar barra lateral)"}
        >
          {theaterMode ? <Minimize2 size={15} /> : <Maximize2 size={15} />}
          <span>{theaterMode ? "Salir cine" : "Modo cine"}</span>
        </button>
      </div>
    </header>
  );
}
