import type { Holding, Portfolio } from "./types";
import { currentAccessToken } from "./auth";

const API_BASE = "/api";

export async function getSessionRole(): Promise<"owner" | "visitor"> {
  const response = await apiFetch("/me", { headers: { Accept: "application/json" }, cache: "no-store" });
  if (!response.ok) throw new Error(`Account access could not be checked (${response.status}).`);
  const body: unknown = await response.json();
  if (typeof body === "object" && body !== null && "role" in body && (body.role === "owner" || body.role === "visitor")) return body.role;
  throw new Error("Account response has an unexpected format.");
}

async function apiFetch(path: string, options: RequestInit): Promise<Response> {
  try {
    const token = await currentAccessToken();
    const headers = new Headers(options.headers);
    if (token) headers.set("Authorization", `Bearer ${token}`);
    return await fetch(`${API_BASE}${path}`, { ...options, headers });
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

export async function listPortfolios(): Promise<Portfolio[]> {
  const response = await apiFetch("/portfolios", { headers: { Accept: "application/json" }, cache: "no-store" });
  if (!response.ok) throw await responseError(response, "Portfolios could not be loaded.");
  const body: unknown = await response.json();
  if (!Array.isArray(body)) throw new Error("Portfolio response has an unexpected format.");
  return body as Portfolio[];
}

export async function createPortfolio(name: string): Promise<Portfolio> {
  const response = await apiFetch("/portfolios", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ name }) });
  if (!response.ok) throw await responseError(response, "Portfolio could not be created.");
  return await response.json() as Portfolio;
}

export async function renamePortfolio(id: string, name: string): Promise<void> {
  const response = await apiFetch(`/portfolios/${encodeURIComponent(id)}`, { method: "PATCH", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ name }) });
  if (!response.ok) throw await responseError(response, "Portfolio could not be renamed.");
}

export async function deletePortfolio(id: string): Promise<void> {
  await mutation(`/portfolios/${encodeURIComponent(id)}`, "DELETE");
}

export async function listHoldings(portfolioId: string): Promise<Holding[]> {
  const response = await apiFetch(`/holdings?portfolio_id=${encodeURIComponent(portfolioId)}`, {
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

export async function addHolding(portfolioId: string, input: { ticker: string; exchange: string; currency: "CAD" | "USD"; quantity?: string }): Promise<void> {
  await mutation(`/holdings?portfolio_id=${encodeURIComponent(portfolioId)}`, "POST", input);
}

export async function deleteHolding(portfolioId: string, holdingId: string): Promise<void> {
  await mutation(`/holdings/${encodeURIComponent(holdingId)}?portfolio_id=${encodeURIComponent(portfolioId)}`, "DELETE");
}
