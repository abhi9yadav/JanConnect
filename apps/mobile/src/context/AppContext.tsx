import React, { createContext, useContext, useEffect, useState } from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { apiDelete, apiGet, apiPost, configureApiClient, getDefaultApiBase } from "../lib/api";
import { disconnectPush } from "../lib/push";
import { DICTIONARY } from "../lib/i18n";
import { getItem, getSecureItem, removeSecureItem, setItem, setSecureItem } from "../lib/storage";
import { FollowedArea, Lang } from "../lib/types";

interface ServerLocation {
  entity_id: string;
  name_en: string;
  name_hi: string | null;
  entity_type: string;
  is_primary: boolean;
}

interface AppContextValue {
  ready: boolean;
  lang: Lang;
  setLang: (lang: Lang) => void;
  t: Record<string, string>;
  followedAreas: FollowedArea[];
  followArea: (area: FollowedArea) => Promise<void>;
  unfollowArea: (id: string) => Promise<void>;
  isFollowed: (id: string) => boolean;
  authToken: string;
  userEmail: string;
  setAuth: (token: string, email: string) => Promise<void>;
  logout: () => Promise<void>;
  apiBaseUrl: string;
  setApiBaseUrl: (url: string) => Promise<void>;
}

const AppContext = createContext<AppContextValue | null>(null);

const LANG_KEY = "janconnect_lang";
const AREAS_KEY = "janconnect_followed_areas";
const TOKEN_KEY = "janconnect_auth_token";
const EMAIL_KEY = "janconnect_auth_email";
const API_BASE_KEY = "janconnect_api_base";

export function AppProviders({ children }: { children: React.ReactNode }) {
  const [queryClient] = useState(
    () =>
      new QueryClient({
        defaultOptions: {
          queries: {
            staleTime: 60_000,
            retry: 1,
          },
        },
      })
  );

  const [ready, setReady] = useState(false);
  const [lang, setLangState] = useState<Lang>("hi");
  const [followedAreas, setFollowedAreas] = useState<FollowedArea[]>([]);
  const [authToken, setAuthToken] = useState("");
  const [userEmail, setUserEmail] = useState("");
  const [apiBaseUrl, setApiBaseUrlState] = useState(getDefaultApiBase());

  useEffect(() => {
    let mounted = true;
    async function hydrate() {
      try {
        const [savedLang, savedAreas, savedToken, savedEmail, savedApiBase] = await Promise.all([
          getItem(LANG_KEY),
          getItem(AREAS_KEY),
          getSecureItem(TOKEN_KEY),
          getItem(EMAIL_KEY),
          getItem(API_BASE_KEY),
        ]);

        if (!mounted) return;
        if (savedLang === "en" || savedLang === "hi") setLangState(savedLang);
        if (savedAreas) {
          try {
            setFollowedAreas(JSON.parse(savedAreas) as FollowedArea[]);
          } catch {
            // ignore corrupted storage
          }
        }
        const resolvedBase = savedApiBase || getDefaultApiBase();
        setApiBaseUrlState(resolvedBase);
        configureApiClient({
          baseUrl: resolvedBase,
          token: savedToken || "",
        });
        if (savedToken) setAuthToken(savedToken);
        if (savedEmail) setUserEmail(savedEmail);
      } finally {
        if (mounted) setReady(true);
      }
    }
    hydrate();
    return () => {
      mounted = false;
    };
  }, []);

  function setLang(next: Lang) {
    setLangState(next);
    setItem(LANG_KEY, next).catch(() => undefined);
  }

  async function setApiBaseUrl(url: string) {
    const clean = url.trim().replace(/\/+$/, "") || getDefaultApiBase();
    if(clean!==apiBaseUrl)await disconnectPush(authToken).catch(()=>undefined);
    setApiBaseUrlState(clean);
    configureApiClient({ baseUrl: clean });
    await setItem(API_BASE_KEY, clean);
    queryClient.invalidateQueries();
  }

  async function syncLocationsFromServer(token: string) {
    try {
      const serverLocs = await apiGet<ServerLocation[]>("/users/me/locations", token);
      if (serverLocs.length > 0) {
        const mapped: FollowedArea[] = serverLocs.map((l) => ({
          id: l.entity_id,
          name_en: l.name_en,
          name_hi: l.name_hi,
          entity_type: l.entity_type,
        }));
        setFollowedAreas(mapped);
        await setItem(AREAS_KEY, JSON.stringify(mapped));
      }
    } catch {
      // ignore if offline or endpoint unavailable
    }
  }

  async function followArea(area: FollowedArea) {
    setFollowedAreas((prev) => {
      if (prev.some((a) => a.id === area.id)) return prev;
      const next = [...prev, area];
      setItem(AREAS_KEY, JSON.stringify(next)).catch(() => undefined);
      return next;
    });
    if (authToken) {
      try {
        await apiPost("/users/me/locations", { entity_id: area.id, is_primary: false }, authToken);
      } catch {
        // local follow already saved
      }
    }
  }

  async function unfollowArea(id: string) {
    setFollowedAreas((prev) => {
      const next = prev.filter((a) => a.id !== id);
      setItem(AREAS_KEY, JSON.stringify(next)).catch(() => undefined);
      return next;
    });
    if (authToken) {
      try {
        await apiDelete(`/users/me/locations/${id}`, authToken);
      } catch {
        // local unfollow already applied
      }
    }
  }

  function isFollowed(id: string) {
    return followedAreas.some((a) => a.id === id);
  }

  async function setAuth(token: string, email: string) {
    setAuthToken(token);
    setUserEmail(email);
    configureApiClient({ token });
    await Promise.all([setSecureItem(TOKEN_KEY, token), setItem(EMAIL_KEY, email)]);
    await syncLocationsFromServer(token);
    queryClient.invalidateQueries();
  }

  async function logout() {
    await disconnectPush(authToken).catch(()=>undefined);
    setAuthToken("");
    setUserEmail("");
    configureApiClient({ token: "" });
    await Promise.all([removeSecureItem(TOKEN_KEY), setItem(EMAIL_KEY, "")]);
    queryClient.invalidateQueries();
  }

  return (
    <QueryClientProvider client={queryClient}>
      <AppContext.Provider
        value={{
          ready,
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
          apiBaseUrl,
          setApiBaseUrl,
        }}
      >
        {children}
      </AppContext.Provider>
    </QueryClientProvider>
  );
}

export function useAppContext() {
  const ctx = useContext(AppContext);
  if (!ctx) throw new Error("useAppContext must be used inside AppProviders");
  return ctx;
}
