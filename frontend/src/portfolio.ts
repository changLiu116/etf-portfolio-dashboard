import type { Currency, Holding } from "./types";

export interface Allocation {
  ticker: string;
  value: number;
  percent: number;
}

export interface PortfolioValue {
  currency: Currency;
  total: number;
  allocations: Allocation[];
}

export function portfolioValue(holdings: Holding[]): PortfolioValue | null {
  if (holdings.length === 0) return null;
  const currency = holdings[0].currency;
  if (holdings.some((holding) => holding.currency !== currency)) return null;

  const values = holdings.map((holding) => {
    if (!holding.quantity || !holding.market_quote) return null;
    if (holding.quote_status !== "cached" && holding.quote_status !== "refreshed") return null;
    if (holding.market_quote.currency !== currency) return null;
    const quantity = Number(holding.quantity);
    const price = Number(holding.market_quote.price);
    if (!Number.isFinite(quantity) || !Number.isFinite(price)) return null;
    if (quantity <= 0 || price < 0) return null;
    return { ticker: holding.ticker, value: quantity * price };
  });

  if (values.some((item) => item === null)) return null;
  const completeValues = values as { ticker: string; value: number }[];
  const total = completeValues.reduce((sum, item) => sum + item.value, 0);
  if (!Number.isFinite(total) || total <= 0) return null;

  const grouped = new Map<string, number>();
  for (const item of completeValues) {
    grouped.set(item.ticker, (grouped.get(item.ticker) ?? 0) + item.value);
  }

  return {
    currency,
    total,
    allocations: [...grouped].map(([ticker, value]) => ({ ticker, value, percent: (value / total) * 100 })),
  };
}

export function formatMoney(value: number | string, currency: string): string {
  const amount = Number(value);
  if (!Number.isFinite(amount)) return "—";
  return new Intl.NumberFormat("en-CA", {
    style: "currency",
    currency,
    maximumFractionDigits: 2,
  }).format(amount);
}

export function formatUpdatedAt(date: Date): string {
  return new Intl.DateTimeFormat("en-CA", {
    year: "numeric",
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
    timeZoneName: "short",
  }).format(date);
}
