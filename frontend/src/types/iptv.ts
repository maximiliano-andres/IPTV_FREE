export interface Channel {
  id: number;
  name: string;
  url: string;
  group: string;
  logo: string;
  tvg_id?: string;
  referer?: string;
  user_agent?: string;
  kind?: "live" | "vod" | "series";
  language?: string;
  language_code?: string;
  backup_urls?: string[];
}

export interface PlaylistSource {
  id: string;
  name: string;
  category: string;
  kind: "local" | "url";
  url?: string;
  path?: string;
  custom?: boolean;
}

export interface SourcesResponse {
  active_source_id: string;
  sources: PlaylistSource[];
}

export interface LanguageOption {
  code: string;
  label: string;
  count: number;
}

export interface ChannelsResponse {
  total: number;
  groups: string[];
  languages?: LanguageOption[];
  items: Channel[];
  active_source_id: string;
  validating?: boolean;
}

export interface Episode {
  id: string | number | null;
  episode_num: number | string | null;
  title: string;
  url: string;
}

export interface SeriesDetails {
  title: string;
  plot: string;
  cover: string;
  seasons: Record<string, Episode[]>;
}

export type ActiveTab = "sources" | "m3u" | "xtream";
export type PlayerStatusKind = "idle" | "loading" | "playing" | "error";

export interface PlaybackRequest {
  title: string;
  url: string;
  backup_urls?: string[];
  referer?: string;
  user_agent?: string;
}
