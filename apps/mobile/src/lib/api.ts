import { Platform } from "react-native";

export function getDefaultApiBase(): string {
  const envUrl = process.env.EXPO_PUBLIC_API_URL;
  if (envUrl && envUrl.trim()) {
    return envUrl.replace(/\/+$/, "");
  }
  // Android emulators reach host localhost via 10.0.2.2
  if (Platform.OS === "android") {
    return "http://10.0.2.2:8000/api/v1";
  }
  return "http://localhost:8000/api/v1";
}

let activeApiBase = getDefaultApiBase();
let activeToken = "";

export function configureApiClient(opts: { baseUrl?: string; token?: string }) {
  if (opts.baseUrl !== undefined) {
    activeApiBase = opts.baseUrl.replace(/\/+$/, "") || getDefaultApiBase();
  }
  if (opts.token !== undefined) {
    activeToken = opts.token;
  }
}

export function getApiBase(): string {
  return activeApiBase;
}

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

async function parseError(resp: Response): Promise<string> {
  const raw = await resp.text();
  try {
    const parsed = JSON.parse(raw) as { detail?: unknown; message?: string };
    if (typeof parsed.detail === "string") return parsed.detail;
    if (Array.isArray(parsed.detail)) {
      return parsed.detail.map((d: { msg?: string }) => d.msg || JSON.stringify(d)).join("; ");
    }
    if (parsed.message) return parsed.message;
  } catch {
    // ignore JSON parse failure
  }
  return raw || `Request failed (${resp.status})`;
}

export async function apiRequest<T>(
  path: string,
  options: {
    method?: "GET" | "POST" | "PUT" | "PATCH" | "DELETE";
    body?: unknown;
    formData?: FormData;
    token?: string;
    baseUrl?: string;
  } = {}
): Promise<T> {
  const base = (options.baseUrl || activeApiBase).replace(/\/+$/, "");
  const token = options.token ?? activeToken;
  const headers: Record<string, string> = {};

  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  let bodyPayload: BodyInit | undefined;
  if (options.formData) {
    bodyPayload = options.formData;
  } else if (options.body !== undefined) {
    headers["Content-Type"] = "application/json";
    bodyPayload = JSON.stringify(options.body);
  }

  const resp = await fetch(`${base}${path}`, {
    method: options.method || "GET",
    headers,
    body: bodyPayload,
  });

  if (!resp.ok) {
    throw new ApiError(resp.status, await parseError(resp));
  }
  if (resp.status === 204) {
    return undefined as T;
  }
  return resp.json() as Promise<T>;
}

export function apiGet<T>(path: string, token?: string): Promise<T> {
  return apiRequest<T>(path, { method: "GET", token });
}

export function apiPost<T>(path: string, body?: unknown, token?: string): Promise<T> {
  return apiRequest<T>(path, { method: "POST", body, token });
}

export function apiPut<T>(path: string, body?: unknown, token?: string): Promise<T> {
  return apiRequest<T>(path, { method: "PUT", body, token });
}

export function apiDelete<T>(path: string, token?: string): Promise<T> {
  return apiRequest<T>(path, { method: "DELETE", token });
}
