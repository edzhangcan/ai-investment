export interface HistoricalPricePoint {
  date: string;
  close: number;
  volume?: number | null;
}

export interface StockData {
  is_valid?: boolean;
  error?: string;
  symbol: string;
  company_name: string;
  market: 'US' | 'CA';
  currency: 'USD' | 'CAD' | string;
  current_price?: number | null;
  previous_close?: number | null;
  fifty_day_sma?: number | null;
  two_hundred_day_sma?: number | null;
  pe_ratio?: number | null;
  ps_ratio?: number | null;
  ev_ebitda?: number | null;
  free_cash_flow?: number | null;
  operating_cash_flow?: number | null;
  net_income?: number | null;
  total_revenue?: number | null;
  revenue_growth?: number | null;
  volume?: number | null;
  average_volume?: number | null;
  historical_series?: HistoricalPricePoint[] | null;
  rsi_14?: number | null;
  dividend_yield_pct?: number | null;
  net_buyback_yield_pct?: number | null;
  total_shareholder_yield_pct?: number | null;
  roic?: number | null;
  dilution_3y_pct?: number | null;
  source: string;
}

export type StockTaxonomyType = 'TREE' | 'GRAIN' | 'VEGETABLE';

export interface TaxonomyResult {
  taxonomy: StockTaxonomyType;
  badge_en: string;
  badge_zh: string;
  holding_rule_en: string;
  holding_rule_zh: string;
  total_shareholder_yield_pct: number;
  net_buyback_yield_pct: number;
  dilution_3y_pct: number;
}


export interface DataProvenance {
  source_mode?: 'LIVE' | 'CACHED' | 'SIMULATED_FALLBACK' | string;
  provider?: string;
  fetched_at?: string;
  staleness_seconds?: number;
  warning_banner?: string | null;
  is_real_time?: boolean;
}


export interface CompanyProfile {
  symbol: string;
  company_name: string;
  sector: string;
  company_background: string;
  growth_catalysts: string[];
  key_catalysts: string[];
  revenue_drivers: string[];
  is_institutional_verified?: boolean;
}


export interface ApiStatusResponse {
  status?: string;
  success?: boolean;
  message?: string;
  symbol?: string;
  [key: string]: unknown;
}


export interface FxRateResponse {
  pair: string;
  rate: number;
  provenance: 'LIVE' | 'CACHED_LIVE' | 'FALLBACK_ESTIMATE' | string;
  as_of_utc: string;
}
