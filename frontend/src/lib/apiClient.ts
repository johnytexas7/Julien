export const DEFAULT_API_BASE_URL = "http://127.0.0.1:8000";
export const BACKEND_UNAVAILABLE_MESSAGE =
  "Le moteur Julien.IA n’est pas disponible. Vérifiez que le backend est démarré.";

type ApiErrorOptions = {
  status?: number;
  details?: unknown[];
  errors?: string[];
  isNetworkError?: boolean;
};

export class ApiError extends Error {
  status?: number;
  details: unknown[];
  errors: string[];
  isNetworkError: boolean;

  constructor(message: string, options: ApiErrorOptions = {}) {
    super(message);
    this.name = "ApiError";
    this.status = options.status;
    this.details = options.details ?? [];
    this.errors = options.errors ?? [];
    this.isNetworkError = Boolean(options.isNetworkError);
  }
}

export const API_BASE_URL = resolveApiBaseUrl();

export function resolveApiBaseUrl() {
  const configured =
    import.meta.env.VITE_API_BASE_URL?.trim() || import.meta.env.VITE_API_URL?.trim();
  if (!configured) {
    console.info(
      `[Julien.IA API] VITE_API_BASE_URL absent; fallback vers ${DEFAULT_API_BASE_URL}.`,
    );
  }
  return (configured || DEFAULT_API_BASE_URL).replace(/\/+$/, "");
}

export async function apiRequest<T>(path: string, init: RequestInit = {}): Promise<T> {
  const url = `${API_BASE_URL}${path}`;
  const method = init.method ?? "GET";
  const headers = new Headers(init.headers);

  if (init.body && !(init.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  console.info(`[Julien.IA API] ${method} ${url}`);

  let response: Response;
  try {
    response = await fetch(url, {
      ...init,
      headers,
    });
  } catch (error) {
    console.error(`[Julien.IA API] Network failure on ${method} ${url}`, error);
    throw new ApiError(BACKEND_UNAVAILABLE_MESSAGE, { isNetworkError: true });
  }

  if (!response.ok) {
    const payload = await readErrorPayload(response);
    console.error(`[Julien.IA API] ${method} ${url} -> ${response.status}`, payload);
    throw new ApiError(payload.message, {
      status: response.status,
      details: payload.details,
      errors: payload.errors,
    });
  }

  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}

async function readErrorPayload(response: Response) {
  const fallback = {
    message: `Erreur API ${response.status}`,
    details: [] as unknown[],
    errors: [] as string[],
  };

  const contentType = response.headers.get("content-type") ?? "";
  if (!contentType.includes("application/json")) {
    const text = await response.text();
    return { ...fallback, message: text.trim() || fallback.message };
  }

  try {
    const payload = (await response.json()) as Record<string, unknown>;
    const detail = payload.detail;
    return {
      message:
        stringValue(payload.message) ??
        stringValue(detail) ??
        fallback.message,
      details: Array.isArray(payload.details)
        ? payload.details
        : Array.isArray(detail)
          ? detail
          : [],
      errors: Array.isArray(payload.errors) ? payload.errors.map(String) : [],
    };
  } catch {
    return fallback;
  }
}

function stringValue(value: unknown) {
  return typeof value === "string" && value.trim() ? value : undefined;
}
