import { useCallback, useEffect, useState } from "react";

/** Single source of truth for app routes, shared by pages and navigation. */
export const ROUTES = {
  upload: "/",
  results: "/results",
} as const;

export type Navigate = (path: string, options?: { replace?: boolean }) => void;

function currentPath(): string {
  if (typeof window === "undefined") return ROUTES.upload;
  return window.location.pathname;
}

/**
 * Minimal History API router.
 *
 * Keeps the app on Vite's SPA fallback (no router dependency), tracks the current pathname,
 * and re-renders on browser back/forward via `popstate`.
 */
export function useRoute() {
  const [path, setPath] = useState(currentPath);

  useEffect(() => {
    const onPopState = () => setPath(currentPath());
    window.addEventListener("popstate", onPopState);
    return () => window.removeEventListener("popstate", onPopState);
  }, []);

  const navigate = useCallback<Navigate>((next, options) => {
    if (typeof window === "undefined") return;
    if (window.location.pathname === next) return;
    if (options?.replace) {
      window.history.replaceState({}, "", next);
    } else {
      window.history.pushState({}, "", next);
    }
    setPath(next);
  }, []);

  return { path, navigate };
}
