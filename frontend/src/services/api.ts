import type { ChannelsResponse, SeriesDetails, SourcesResponse } from "../types/iptv";

const API_BASE = (import.meta.env.VITE_API_BASE || "").replace(/\/$/, "");

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, options);
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.detail || `Error HTTP ${res.status}`);
  }
  return data as T;
}

export const api = {
  getSources(): Promise<SourcesResponse> {
    return request<SourcesResponse>("/api/sources");
  },

  selectSource(sourceId: string, force = false): Promise<{ total: number; message: string }> {
    return request(`/api/sources/${encodeURIComponent(sourceId)}/select?force=${force}`, {
      method: "POST",
    });
  },

  createSource(payload: {
    name: string;
    url: string;
    category?: string;
  }): Promise<{ total: number; message: string }> {
    return request("/api/sources", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ category: "Mis Listas", ...payload }),
    });
  },

  deleteSource(sourceId: string): Promise<{ message: string }> {
    return request(`/api/sources/${encodeURIComponent(sourceId)}`, { method: "DELETE" });
  },

  getChannels(
    params: { q?: string; group?: string; hdOnly?: boolean; lang?: string; limit?: number } = {}
  ): Promise<ChannelsResponse> {
    const qs = new URLSearchParams({
      q: params.q || "",
      group: params.group || "",
      hd_only: params.hdOnly ? "true" : "false",
      lang: params.lang || "",
      limit: String(params.limit || 500),
    });
    return request<ChannelsResponse>(`/api/channels?${qs.toString()}`);
  },

  loadDemo(): Promise<{ total: number; message: string }> {
    return request("/api/playlist/demo", { method: "POST" });
  },

  loadPlaylistUrl(url: string): Promise<{ total: number; message: string }> {
    return request("/api/playlist/url", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ url }),
    });
  },

  uploadPlaylist(file: File): Promise<{ total: number; message: string }> {
    const form = new FormData();
    form.append("file", file);
    return request("/api/playlist/upload", { method: "POST", body: form });
  },

  loadXtreamCatalog(payload: {
    server: string;
    username: string;
    password: string;
    content_type: "live" | "vod" | "series";
  }): Promise<{ total: number; groups: string[] }> {
    return request("/api/xtream/catalog", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
  },

  getXtreamSeries(
    seriesId: number,
    payload: { server: string; username: string; password: string }
  ): Promise<SeriesDetails> {
    return request<SeriesDetails>(`/api/xtream/series/${seriesId}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
  },

  buildProxyUrl(rawUrl: string, opts?: { referer?: string; user_agent?: string }): string {
    const params = new URLSearchParams({ url: rawUrl });
    if (opts?.referer) params.set("referer", opts.referer);
    if (opts?.user_agent) params.set("ua", opts.user_agent);
    return `${API_BASE}/api/proxy?${params.toString()}`;
  },
};
