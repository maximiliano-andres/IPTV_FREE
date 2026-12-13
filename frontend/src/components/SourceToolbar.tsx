import { useState } from "react";
import { RefreshCw, Sparkles, Trash2, Upload } from "lucide-react";
import type { ActiveTab, PlaylistSource } from "../types/iptv";

interface SourceToolbarProps {
  activeTab: ActiveTab;
  sources: PlaylistSource[];
  activeSourceId: string;
  loadingSource: boolean;
  onSelectSource: (sourceId: string, force?: boolean) => void;
  onCreateSource: (name: string, url: string) => Promise<void>;
  onDeleteSource: (sourceId: string) => void;
  onLoadUrl: (url: string) => Promise<void>;
  onUploadFile: (file: File) => Promise<void>;
  onLoadDemo: () => void;
  onConnectXtream: (creds: {
    server: string;
    username: string;
    password: string;
    content_type: "live" | "vod" | "series";
  }) => Promise<void>;
}

export function SourceToolbar({
  activeTab,
  sources,
  activeSourceId,
  loadingSource,
  onSelectSource,
  onCreateSource,
  onDeleteSource,
  onLoadUrl,
  onUploadFile,
  onLoadDemo,
  onConnectXtream,
}: SourceToolbarProps) {
  const [newName, setNewName] = useState("");
  const [m3uUrl, setM3uUrl] = useState("");
  const [server, setServer] = useState("");
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [xtreamType, setXtreamType] = useState<"live" | "vod" | "series">("live");

  const activeSource = sources.find((s) => s.id === activeSourceId);
  const grouped = sources.reduce<Record<string, PlaylistSource[]>>((acc, src) => {
    const key = src.category || "Otras";
    if (!acc[key]) acc[key] = [];
    acc[key].push(src);
    return acc;
  }, {});

  const handleSaveSource = async () => {
    if (!newName.trim() || !m3uUrl.trim()) return;
    await onCreateSource(newName.trim(), m3uUrl.trim());
    setNewName("");
    setM3uUrl("");
  };

  return (
    <section className="source-toolbar">
      {activeTab === "sources" && (
        <div className="toolbar-row">
          <span className="toolbar-label">Fuente activa</span>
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
              className="btn-danger push-right"
              onClick={() => onDeleteSource(activeSource.id)}
            >
              <Trash2 size={14} />
              <span>Eliminar</span>
            </button>
          )}
        </div>
      )}

      {activeTab === "m3u" && (
        <div className="toolbar-row">
          <input
            className="glass-input compact"
            type="text"
            placeholder="Nombre (ej: Cine Latino)"
            value={newName}
            onChange={(e) => setNewName(e.target.value)}
          />
          <input
            className="glass-input grow"
            type="url"
            placeholder="https://...lista.m3u8"
            value={m3uUrl}
            onChange={(e) => setM3uUrl(e.target.value)}
          />
          <button type="button" className="btn-primary" onClick={handleSaveSource}>
            Guardar y Conectar
          </button>
          <button
            type="button"
            className="btn-glass"
            onClick={() => m3uUrl.trim() && onLoadUrl(m3uUrl.trim())}
          >
            Solo Probar
          </button>
          <label className="btn-ghost file-trigger">
            <Upload size={14} />
            <span>Subir .m3u</span>
            <input
              type="file"
              accept=".m3u,.m3u8,.txt"
              hidden
              onChange={(e) => {
                const f = e.target.files?.[0];
                if (f) onUploadFile(f);
              }}
            />
          </label>
        </div>
      )}

      {activeTab === "xtream" && (
        <div className="toolbar-row">
          <input
            className="glass-input grow"
            type="text"
            placeholder="Servidor (ej: http://servidor:8080)"
            value={server}
            onChange={(e) => setServer(e.target.value)}
          />
          <input
            className="glass-input compact"
            type="text"
            placeholder="Usuario"
            value={username}
            onChange={(e) => setUsername(e.target.value)}
          />
          <input
            className="glass-input compact"
            type="password"
            placeholder="Contraseña"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
          />
          <select
            className="glass-select"
            value={xtreamType}
            onChange={(e) => setXtreamType(e.target.value as "live" | "vod" | "series")}
          >
            <option value="live">TV en Vivo</option>
            <option value="series">Series</option>
            <option value="vod">Películas</option>
          </select>
          <button
            type="button"
            className="btn-primary"
            onClick={() =>
              onConnectXtream({
                server: server.trim(),
                username: username.trim(),
                password: password.trim(),
                content_type: xtreamType,
              })
            }
          >
            Conectar
          </button>
        </div>
      )}
    </section>
  );
}
