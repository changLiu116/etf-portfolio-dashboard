export type Currency = "CAD" | "USD";

export interface Portfolio {
  portfolio_id: string;
  name: string;
  created_at: string;
  is_default: boolean;
}

export type QuoteStatus =
  | "cached"
  | "refreshed"
  | "stale"
  | "unavailable"
  | "unsupported_market";

export interface MarketQuote {
  symbol: string;
  exchange: string;
  currency: string;
  price: string;
  timestamp: number;
  source: string;
  fetched_at: string;
}

export interface Holding {
  holding_id: string;
  ticker: string;
  exchange: string;
  currency: Currency;
  instrument_type?: "ETF" | "Common Stock" | null;
  account?: string | null;
  quantity?: string | null;
  average_cost?: string | null;
  created_at: string;
  updated_at: string;
  market_quote?: MarketQuote | null;
  quote_status: QuoteStatus;
}
