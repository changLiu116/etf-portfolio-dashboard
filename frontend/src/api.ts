import type { Holding } from "./types";

const API_BASE = "/api";

async function apiFetch(path: string, options: RequestInit): Promise<Response> {
  try {
    return await fetch(`${API_BASE}${path}`, options);
  } catch {
    throw new Error(import.meta.env.DEV
      ? "Local backend is unavailable. Start it with ./backend/run-local.sh and try again."
      : "The API could not be reached. Please try again.");
  }
}

async function responseError(response: Response, fallback: string): Promise<Error> {
  try {
    const body: unknown = await response.json();
    if (typeof body === "object" && body !== null && "detail" in body) {
      if (typeof body.detail === "string") return new Error(body.detail);
      if (Array.isArray(body.detail)) {
        const messages = body.detail.map((item: unknown) => typeof item === "object" && item !== null && "msg" in item && typeof item.msg === "string" ? item.msg : null).filter(Boolean);
        if (messages.length) return new Error(messages.join("; "));
      }
    }
  } catch { /* Use the fallback for non-JSON responses. */ }
  return new Error(import.meta.env.DEV && response.status >= 500
    ? `${fallback} Check that the local backend is running on port 8000.`
    : fallback);
}

export async function listHoldings(): Promise<Holding[]> {
  const response = await apiFetch("/holdings", {
    headers: { Accept: "application/json" },
    cache: "no-store",
  });

  if (!response.ok) {
    throw await responseError(response, "The portfolio could not be loaded.");
  }

  const body: unknown = await response.json();
  if (!Array.isArray(body)) {
    throw new Error("The portfolio response has an unexpected format.");
  }
  return body as Holding[];
}

async function mutation(path: string, method: "POST" | "DELETE", body?: object): Promise<void> {
  const response = await apiFetch(path, {
    method,
    headers: body ? { "Content-Type": "application/json", Accept: "application/json" } : undefined,
    body: body ? JSON.stringify(body) : undefined,
  });
  if (response.ok) return;
  throw await responseError(response, `The request failed (${response.status}).`);
}

export async function addHolding(input: { ticker: string; exchange: string; currency: "CAD" | "USD"; quantity?: string }): Promise<void> {
  await mutation("/holdings", "POST", input);
}

export async function deleteHolding(holdingId: string): Promise<void> {
  await mutation(`/holdings/${encodeURIComponent(holdingId)}`, "DELETE");
}
