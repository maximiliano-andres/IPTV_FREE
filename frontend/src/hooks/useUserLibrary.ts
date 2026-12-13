import { useCallback, useMemo, useState } from "react";
import type { Channel } from "../types/iptv";

const FAV_KEY = "iptv_studio_favorites_v1";
const RECENTS_KEY = "iptv_studio_recents_v1";
const MAX_RECENTS = 16;

function readStorage(key: string): Channel[] {
  try {
    const raw = window.localStorage.getItem(key);
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed) ? (parsed as Channel[]) : [];
  } catch {
    return [];
  }
}

function writeStorage(key: string, items: Channel[]): void {
  try {
    window.localStorage.setItem(key, JSON.stringify(items));
  } catch {
    // Ignorar cuotas de almacenamiento en modo privado
  }
}

export function useUserLibrary() {
  const [favorites, setFavorites] = useState<Channel[]>(() => readStorage(FAV_KEY));
  const [recents, setRecents] = useState<Channel[]>(() => readStorage(RECENTS_KEY));

  const favoriteUrls = useMemo(() => new Set(favorites.map((c) => c.url)), [favorites]);

  const toggleFavorite = useCallback((channel: Channel) => {
    if (!channel.url) return;
    setFavorites((prev) => {
      const exists = prev.some((c) => c.url === channel.url);
      const next = exists ? prev.filter((c) => c.url !== channel.url) : [channel, ...prev];
      writeStorage(FAV_KEY, next);
      return next;
    });
  }, []);

  const recordRecent = useCallback((channel: Channel) => {
    if (!channel.url) return;
    setRecents((prev) => {
      const filtered = prev.filter((c) => c.url !== channel.url);
      const next = [channel, ...filtered].slice(0, MAX_RECENTS);
      writeStorage(RECENTS_KEY, next);
      return next;
    });
  }, []);

  return {
    favorites,
    recents,
    favoriteUrls,
    toggleFavorite,
    recordRecent,
  };
}
