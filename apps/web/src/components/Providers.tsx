"use client";

import { createContext, useContext, useEffect, useState } from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { DICTIONARY, Lang } from "@/lib/i18n";

export interface FollowedArea {
  id: string;
  name_en: string;
  name_hi: string | null;
  entity_type: string;
}

interface AppContextValue {
  lang: Lang;
  setLang: (lang: Lang) => void;
  t: Record<string, string>;
  followedAreas: FollowedArea[];
  followArea: (area: FollowedArea) => void;
  unfollowArea: (id: string) => void;
  isFollowed: (id: string) => boolean;
  authToken: string;
  userEmail: string;
  setAuth: (token: string, email: string) => void;
  logout: () => void;
}

const AppContext = createContext<AppContextValue | null>(null);

const LANG_KEY = "janconnect_lang";
const AREAS_KEY = "janconnect_followed_areas";
const TOKEN_KEY = "janconnect_auth_token";
const EMAIL_KEY = "janconnect_auth_email";

export function Providers({ children }: { children: React.ReactNode }) {
  const [queryClient] = useState(
    () =>
      new QueryClient({
        defaultOptions: { queries: { staleTime: 60_000, retry: 1 } },
      })
  );
  const [lang, setLangState] = useState<Lang>("hi");
  const [followedAreas, setFollowedAreas] = useState<FollowedArea[]>([]);
  const [authToken, setAuthToken] = useState<string>("");
  const [userEmail, setUserEmail] = useState<string>("");

  useEffect(() => {
    try {
      const savedLang = localStorage.getItem(LANG_KEY);
      if (savedLang === "en" || savedLang === "hi") setLangState(savedLang);
      const savedAreas = localStorage.getItem(AREAS_KEY);
      if (savedAreas) setFollowedAreas(JSON.parse(savedAreas));
      const savedTok = localStorage.getItem(TOKEN_KEY);
      const savedEmail = localStorage.getItem(EMAIL_KEY);
      if (savedTok) setAuthToken(savedTok);
      if (savedEmail) setUserEmail(savedEmail);
    } catch {
      // ignore
    }

    if ("serviceWorker" in navigator) {
      navigator.serviceWorker.register("/sw.js").catch(() => undefined);
    }
  }, []);

  function setLang(next: Lang) {
    setLangState(next);
    try {
      localStorage.setItem(LANG_KEY, next);
    } catch {
      // ignore
    }
  }

  function followArea(area: FollowedArea) {
    setFollowedAreas((prev) => {
      if (prev.some((a) => a.id === area.id)) return prev;
      const next = [...prev, area];
      try {
        localStorage.setItem(AREAS_KEY, JSON.stringify(next));
      } catch {
        // ignore
      }
      return next;
    });
  }

  function unfollowArea(id: string) {
    setFollowedAreas((prev) => {
      const next = prev.filter((a) => a.id !== id);
      try {
        localStorage.setItem(AREAS_KEY, JSON.stringify(next));
      } catch {
        // ignore
      }
      return next;
    });
  }

  function isFollowed(id: string) {
    return followedAreas.some((a) => a.id === id);
  }

  function setAuth(token: string, email: string) {
    setAuthToken(token);
    setUserEmail(email);
    try {
      localStorage.setItem(TOKEN_KEY, token);
      localStorage.setItem(EMAIL_KEY, email);
    } catch {
      // ignore
    }
  }

  function logout() {
    setAuthToken("");
    setUserEmail("");
    try {
      localStorage.removeItem(TOKEN_KEY);
      localStorage.removeItem(EMAIL_KEY);
    } catch {
      // ignore
    }
  }

  return (
    <QueryClientProvider client={queryClient}>
      <AppContext.Provider
        value={{
          lang,
          setLang,
          t: DICTIONARY[lang],
          followedAreas,
          followArea,
          unfollowArea,
          isFollowed,
          authToken,
          userEmail,
          setAuth,
          logout,
        }}
      >
        {children}
      </AppContext.Provider>
    </QueryClientProvider>
  );
}

export function useAppContext() {
  const ctx = useContext(AppContext);
  if (!ctx) throw new Error("useAppContext must be used inside Providers");
  return ctx;
}
