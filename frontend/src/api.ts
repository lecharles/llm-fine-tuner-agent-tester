// Single door to the backend. Every screen's data calls go through here.
// In dev, /api is proxied to FastAPI on :8000; in prod it's the same-origin API
// path. So we always use relative /api URLs and never hardcode a host.

const BASE = "/api";
const TOKEN_KEY="***";

// S109: the one door now says WHICH failure, not just that one happened.
// ApiError keeps Error's contract (instanceof Error, same .message text every
// existing catch already prints) and adds .status so a caller can special-
// case a code — the Train page uses 409 (S59's "one run at a time").
export class ApiError extends Error {
    status: number;

    constructor(message: string, status: number) {
        super(message);
        this.name = "ApiError";
        this.status = status;
    }
}

// JWT storage. The token lives in localStorage so it survives a page refresh.
export function getToken(): string | null {
    return localStorage.getItem(TOKEN_KEY);
}
export function setToken(token: string): void {
    localStorage.setItem(TOKEN_KEY, token);
}
export function clearToken(): void {
    localStorage.removeItem(TOKEN_KEY);
}

type ApiOptions = {
    method?: string;
    body?: unknown; // plain object -> JSON; URLSearchParams -> form-encoded (for login)
    headers?: Record<string, string>;
};

export async function apiFetch<T>(path: string, options: ApiOptions = {}): Promise<T> {
    const headers: Record<string, string> = { ...options.headers };

    // Attach the JWT if we have one, so protected routes accept the request.
    const token = getToken();
    if (token) {
        headers["Authorization"] = `Bearer ${token}`;
    }

    // Choose the encoding: plain objects go as JSON; URLSearchParams are left
    // alone so the browser sets form-encoding, which the OAuth2 login expects.
    let body: BodyInit | undefined;
    if (options.body instanceof URLSearchParams) {
        body = options.body;
    } else if (options.body !== undefined) {
        headers["Content-Type"] = "application/json";
        body = JSON.stringify(options.body);
    }

    const response = await fetch(`${BASE}${path}`, {
        method: options.method ?? "GET",
        headers,
        body,
    });

    // A dead or missing token: drop it and send the user to log in. The guard
    // avoids a redirect loop when the failing call IS the login attempt.
    if (response.status === 401) {
        clearToken();
        if (window.location.pathname !== "/login") {
            window.location.href = "/login";
        }
        throw new Error("Unauthorized");
    }

    if (!response.ok) {
        // FastAPI sends errors as { detail: "..." }; surface that when present.
        const err = await response.json().catch(() => null);
        throw new ApiError(err?.detail ?? `Request failed: ${response.status}`, response.status);
    }

    // 204 No Content (e.g. after a delete) has no body to parse.
    if (response.status === 204) {
        return null as T;
    }

    return response.json() as Promise<T>;
}

// S68 (Search 2): the full-text search door. Thin wrapper over apiFetch so
// every screen builds the /api/search query the same way (encodeURIComponent,
// bounded limit — the server caps at 100 and 400s on queries with no terms).
export function apiSearch<T>(q: string, limit = 20): Promise<T> {
    return apiFetch<T>(`/search?q=${encodeURIComponent(q)}&limit=${limit}`);
}

// Multipart upload (S12, issue #14): file -> backend. The browser sets the
// multipart Content-Type itself, so we only attach the auth header.
export async function apiUpload<T>(path: string, file: File): Promise<T> {
    const form = new FormData();
    form.append("file", file);

    const headers: Record<string, string> = {};
    const token = getToken();
    if (token) {
        headers["Authorization"] = `Bearer ${token}`;
    }

    const response = await fetch(`${BASE}${path}`, {
        method: "POST",
        headers,
        body: form,
    });

    if (response.status === 401) {
        clearToken();
        if (window.location.pathname !== "/login") {
            window.location.href = "/login";
        }
        throw new Error("Unauthorized");
    }
    if (!response.ok) {
        const err = await response.json().catch(() => null);
        throw new ApiError(err?.detail ?? `Upload failed: ${response.status}`, response.status);
    }
    return response.json() as Promise<T>;
}

// S61 (Export 1): file download with the JWT attached. apiFetch parses JSON,
// so binary/attachment responses need their own path: fetch -> blob -> a
// temporary object URL clicked by a synthetic anchor. The server sets
// Content-Disposition; the `fallback` name is only used if we can't read it.
export async function apiDownload(path: string, fallback: string): Promise<void> {
    const headers: Record<string, string> = {};
    const token = getToken();
    if (token) {
        headers["Authorization"] = `Bearer ${token}`;
    }

    const response = await fetch(`${BASE}${path}`, { headers });

    if (response.status === 401) {
        clearToken();
        if (window.location.pathname !== "/login") {
            window.location.href = "/login";
        }
        throw new Error("Unauthorized");
    }
    if (!response.ok) {
        const err = await response.json().catch(() => null);
        throw new ApiError(err?.detail ?? `Download failed: ${response.status}`, response.status);
    }

    const blob = await response.blob();
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = fallback;
    document.body.appendChild(anchor);
    anchor.click();
    anchor.remove();
    URL.revokeObjectURL(url);
}