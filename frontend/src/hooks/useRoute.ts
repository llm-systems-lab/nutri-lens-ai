import { useCallback, useEffect, useState } from "react";

/** Single source of truth for app routes, shared by pages and navigation. */
export const ROUTES = {
  upload: "/",
  results: "/results",
  history: "/history",
} as const;

export type Navigate = (path: string, options?: { replace?: boolean }) => void;

type Location = { path: string; search: string };

function readLocation(): Location {
  if (typeof window === "undefined") return { path: ROUTES.upload, search: "" };
  return { path: window.location.pathname, search: window.location.search };
}

/**
 * Minimal History API router.
 *
 * Keeps the app on Vite's SPA fallback (no router dependency), tracks pathname and search, and
 * re-renders on browser back/forward via `popstate`.
 */
export function useRoute() {
  const [location, setLocation] = useState<Location>(readLocation);

  useEffect(() => {
    const onPopState = () => setLocation(readLocation());
    window.addEventListener("popstate", onPopState);
    return () => window.removeEventListener("popstate", onPopState);
  }, []);

  const navigate = useCallback<Navigate>((next, options) => {
    if (typeof window === "undefined") return;
    const target = next.startsWith("/") ? next : `/${next}`;
    if (`${window.location.pathname}${window.location.search}` === target) return;
    if (options?.replace) {
      window.history.replaceState({}, "", target);
    } else {
      window.history.pushState({}, "", target);
    }
    setLocation(readLocation());
  }, []);

  return { path: location.path, search: location.search, navigate };
}
