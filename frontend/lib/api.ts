export const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000";

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

const RETRY_STATUSES = new Set([502, 503, 504]);

function sleep(ms: number) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

export async function api<T>(path: string, options: RequestInit = {}, token?: string | null): Promise<T> {
  const headers = new Headers(options.headers);
  const isForm = typeof FormData !== "undefined" && options.body instanceof FormData;
  if (!isForm && options.body && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  if (token) headers.set("Authorization", `Bearer ${token}`);

  let lastMessage = "The server did not answer.";
  for (let attempt = 0; attempt < 4; attempt += 1) {
    try {
      const response = await fetch(`${API_BASE}${path}`, { ...options, headers, cache: "no-store" });
      if (RETRY_STATUSES.has(response.status) && attempt < 3) {
        await sleep(1500 * (attempt + 1));
        continue;
      }
      const text = await response.text();
      let body: unknown = null;
      if (text) {
        try {
          body = JSON.parse(text);
        } catch {
          body = { detail: text };
        }
      }
      if (!response.ok) {
        const detail = (body as { detail?: unknown } | null)?.detail;
        const message = typeof detail === "string" ? detail : detail ? JSON.stringify(detail) : response.statusText;
        throw new ApiError(response.status, message);
      }
      return body as T;
    } catch (error) {
      if (error instanceof ApiError) throw error;
      lastMessage = "Waking up the server… a free instance can take a minute after it has been asleep. Try again, or use the offline demo.";
      if (attempt < 3) {
        await sleep(1500 * (attempt + 1));
        continue;
      }
    }
  }
  throw new ApiError(0, lastMessage);
}
