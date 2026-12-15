export interface SentimentData {
  score: number;
  tone: string;
  hawkish_signals_detected: number;
  dovish_signals_detected: number;
}

export interface GoldBoardData {
  gold_price_usd?: number;
  gold_price_cad?: number;
  gold_log_yoy_pct: number;
  tips_10y_real_yield_pct: number;
  is_fiscal_dominance_decoupled: boolean;
  regime_en: string;
  regime_zh: string;
}

export interface BigPictureMacro {
  country?: string;
  country_name?: string;
  currency?: string;
  modified_buffett_ratio: number;
  modified_buffett_pct: number;
  aiae_allocation_pct: number;
  equity_risk_premium_pct: number;
  dgs10_yield_pct?: number;
  dfii10_tips_real_yield_pct?: number;
  fed_walcl_trillion?: number;
  us_debt_trillion?: number;
  money_market_trillion?: number;
  goc_10y_yield_pct?: number;
  goc_real_return_yield_pct?: number;
  boc_assets_billion_cad?: number;
  ca_debt_trillion_cad?: number;
  money_market_trillion_cad?: number;
  cad_usd_rate?: number;
  usd_cad_rate?: number;
  household_debt_to_income_pct?: number;
  gold_board: GoldBoardData;
}

export interface MacroCrossAssetRow {
  symbol: string;
  tickers_us?: string;
  tickers_ca?: string;
  name_en: string;
  name_zh: string;
  role_en: string;
  role_zh: string;
  price: number;
  change_pct: number;
  vs_50d_pct: number;
  vs_100d_pct: number;
  vs_250d_pct: number;
  rvol_10_pct: number;
  regime_signal: 'ON' | 'CAUTION' | 'OFF' | string;
  is_live: boolean;
}

export interface MacroVolCreditStress {
  vxn: number;
  vix: number;
  vix3m: number;
  vix_term_ratio: number;
  term_state: 'CONTANGO' | 'BACKWARDATION' | string;
  hyg_change_pct: number;
  stress_level: 'CALM' | 'ELEVATED' | 'HIGH_STRESS' | string;
}

export interface LeverageDragTier {
  leverage: number;
  label: string;
  vol_drag_pct: number;
  financing_drag_pct: number;
  expense_ratio_pct: number;
  total_annual_drag_pct: number;
  is_excess_drag: boolean;
}

export interface MacroRatesAndDrag {
  fed_funds_pct: number;
  boc_rate_pct: number;
  irx_tbill_pct?: number;
  drag_rf_source?: string;
  policy_rates_provenance?: {
    source_mode: string;
    fed_funds_as_of: string;
    boc_rate_as_of: string;
    note_en: string;
    note_zh: string;
  };
  us_10y_pct: number;
  yield_spread_10y_2y: number;
  dxy_price: number;
  usdcad_rate: number;
  leverage_drag_estimate: {
    sigma_pct_used: number;
    rf_pct_used: number;
    drag_3x_pct: number;
    drag_2x_pct: number;
    drag_1x_pct: number;
    excess_drag_warning: boolean;
    tiers: LeverageDragTier[];
  };
}

export interface MacroQuantRegimeResponse {
  generated_at_utc: string;
  source: string;
  cross_asset_matrix: MacroCrossAssetRow[];
  vol_credit_stress: MacroVolCreditStress;
  rates_and_drag: MacroRatesAndDrag;
}

export interface MacroData {
  country?: string;
  country_name?: string;
  country_flag?: string;
  cycle_stage: string;
  cycle_code: string;
  plain_explanation: string;
  us_indicators?: Record<string, any>;
  ca_indicators?: Record<string, any>;
  active_indicators?: Record<string, any>;
  fed_sentiment?: SentimentData;
  boc_sentiment?: SentimentData;
  central_bank_sentiment?: SentimentData;
  recommended_overweights: string[];
  recommended_underweights: string[];
  empirical_supporting_facts?: Array<{
    indicator: string;
    value: string;
    source: string;
    impact: string;
  }>;
  policy_news?: Array<{
    title: string;
    source: string;
    url: string;
    published_at: string;
    summary: string;
    credibility_tier: string;
    relevance: string;
  }>;
  credible_sources?: Array<{
    name: string;
    domain: string;
    type: string;
  }>;
  big_picture?: BigPictureMacro;
}

