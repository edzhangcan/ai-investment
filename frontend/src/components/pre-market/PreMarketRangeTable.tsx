import React, { useState } from 'react';
import { Target, ChevronDown, ChevronUp, ArrowUpRight, AlertTriangle, Calendar } from 'lucide-react';
import { PreMarketAssetRange } from '../../types';
import { BilingualHoverCard } from '../BilingualHoverCard';

interface PreMarketRangeTableProps {
  assetRanges: PreMarketAssetRange[];
  eodRegimeHint: {
    strategy_profile?: string | null;
    primary_etf?: string;
    gold_etf?: string;
    cash_etf?: string;
    regime_code?: string;
    regime_label_en?: string;
    regime_label_zh?: string;
    target_long_pct?: number;
    target_gold_pct?: number;
    target_cash_pct?: number;
  } | null;
  onSelectTicker: (symbol: string) => void;
  onOpenWatchlist: () => void;
  onOpenEodKanban: () => void;
  isZh: boolean;
}

const getStatusBadgeClass = (flag: string): string => {
  switch (flag) {
    case 'FLOOR_THREAT':
    case 'GAP_DOWN_SHOCK':
      return 'prism-badge-negative';
    case 'EARNINGS_HOT_ZONE':
    case 'EARNINGS_APPROACHING':
    case 'CHASE_TRAP':
      return 'prism-badge-warning';
    case 'PROFIT_TARGET_TEST':
      return 'prism-badge-positive';
    default:
      return 'prism-badge-neutral';
  }
};

export const PreMarketRangeTable: React.FC<PreMarketRangeTableProps> = ({
  assetRanges,
  eodRegimeHint,
  onSelectTicker,
  onOpenWatchlist,
  onOpenEodKanban,
  isZh,
}) => {
  const [expandedSymbol, setExpandedSymbol] = useState<string | null>(null);

  const primaryEtf = assetRanges[0];
  const holdings = assetRanges.slice(1);

  const renderRangeBar = (item: PreMarketAssetRange) => {
    const minBand = item.stress_low;
    const maxBand = item.stretch_high;
    const span = Math.max(0.01, maxBand - minBand);
    const toPct = (v: number) => Math.max(0, Math.min(100, ((v - minBand) / span) * 100));

    const expLoPct = toPct(item.expected_low);
    const expHiPct = toPct(item.expected_high);
    const refPct = toPct(item.ref_price);
    const floorPct = item.falsification_floor ? toPct(item.falsification_floor) : null;
    const targetPct = item.target_sell_price ? toPct(item.target_sell_price) : null;

    return (
      <div className="space-y-1 min-w-[200px]">
        <div className="relative h-3 rounded-[4px] bg-surface-subtle border border-border-subtle">
          {/* 1-sigma Normal Expected Envelope */}
          <div
            className="absolute top-0 bottom-0 bg-positive/25 border-x border-positive-border"
            style={{ left: `${expLoPct}%`, width: `${Math.max(4, expHiPct - expLoPct)}%` }}
            title={`1σ Expected Range: ${item.expected_low} – ${item.expected_high}`}
          />
          {/* Falsification Floor Marker (Holdings) */}
          {floorPct !== null && item.falsification_floor! >= minBand && item.falsification_floor! <= maxBand && (
            <div
              className="absolute -top-0.5 -bottom-0.5 w-0.5 bg-brand"
              style={{ left: `${floorPct}%` }}
              title={`Falsification Floor: ${item.falsification_floor}`}
            />
          )}
          {/* Profit Target Marker (Holdings) */}
          {targetPct !== null && item.target_sell_price! >= minBand && item.target_sell_price! <= maxBand && (
            <div
              className="absolute -top-0.5 -bottom-0.5 w-0.5 bg-positive"
              style={{ left: `${targetPct}%` }}
              title={`Profit Target: ${item.target_sell_price}`}
            />
          )}
          {/* Live Pre-Market Ref Price Dot */}
          <div
            className="absolute top-1/2 -translate-y-1/2 w-2.5 h-2.5 rounded-full bg-content-primary border border-surface"
            style={{ left: `calc(${refPct}% - 5px)` }}
            title={`Pre-Market Ref: ${item.ref_price}`}
          />
        </div>
        <div className="flex items-center justify-between text-xs font-mono tabular-nums">
          <span className="text-content-muted">{item.stress_low.toFixed(2)}</span>
          <span className="font-semibold text-content-primary">
            [{item.expected_low.toFixed(2)} – {item.expected_high.toFixed(2)}]
          </span>
          <span className="text-content-muted">{item.stretch_high.toFixed(2)}</span>
        </div>
      </div>
    );
  };

  const renderAssetRow = (item: PreMarketAssetRange, isPinnedPrimary = false) => {
    const isExpanded = expandedSymbol === item.symbol;
    const gapColor =
      item.overnight_gap_pct > 0
        ? 'text-positive'
        : item.overnight_gap_pct < 0
        ? 'text-brand'
        : 'text-content-muted';

    return (
      <div
        key={item.symbol}
        className={`border rounded-[4px] transition-colors ${
          isPinnedPrimary
            ? 'border-border-ink bg-surface-subtle/60'
            : 'border-border-subtle bg-surface'
        }`}
      >
        <div
          role="button"
          tabIndex={0}
          onClick={() => setExpandedSymbol(isExpanded ? null : item.symbol)}
          onKeyDown={(e) => e.key === 'Enter' && setExpandedSymbol(isExpanded ? null : item.symbol)}
          className="p-3.5 grid grid-cols-1 md:grid-cols-12 gap-3 items-center cursor-pointer hover:bg-surface-subtle/70 transition-colors"
        >
          {/* Symbol + Name + Meta (3 cols) */}
          <div className="md:col-span-3 min-w-0 space-y-1">
            <div className="flex items-center gap-2 flex-wrap">
              <span className="text-sm font-semibold font-mono text-content-primary">
                {item.symbol}
              </span>
              {isPinnedPrimary && (
                <span className="prism-badge-brand font-mono">
                  {eodRegimeHint?.strategy_profile === 'PRISM_SHIELD_2X'
                    ? isZh ? '2x 棱镜护盾' : '2x SHIELD'
                    : eodRegimeHint?.strategy_profile === 'CORE_1X_DEFENSIVE'
                      ? isZh ? '1x 核心基石' : '1x CORE'
                      : eodRegimeHint?.strategy_profile === 'MULTI_ASSET_1X_CONSERVATIVE'
                        ? isZh ? '1x 多资产动量' : '1x MULTI'
                        : isZh ? '3x 核心杠杆' : '3x GROWTH'}
                </span>
              )}
              {item.days_to_earnings !== null && item.days_to_earnings >= 0 && item.days_to_earnings <= 14 && (
                <span
                  className={`font-mono flex items-center gap-1 ${
                    item.days_to_earnings <= 2 ? 'prism-badge-negative' : 'prism-badge-warning'
                  }`}
                >
                  <Calendar className="w-3 h-3" />
                  <span>{item.days_to_earnings === 0 ? (isZh ? '今日财报' : 'EARN TODAY') : `${item.days_to_earnings}d`}</span>
                </span>
              )}
              {item.earnings_iv_warning && (
                <span className="prism-badge-negative font-mono">
                  {isZh ? '财报波动突增' : 'IV JUMP RISK'}
                </span>
              )}
            </div>
            <p className="text-xs text-content-muted truncate font-editorial">
              {item.company_name}
              {item.unrealized_pnl_pct !== null && (
                <span className="ml-2 font-mono">
                  (P&L {item.unrealized_pnl_pct >= 0 ? '+' : ''}
                  {item.unrealized_pnl_pct}%)
                </span>
              )}
            </p>
          </div>

          {/* Live Ref & AH / PM Deltas (3 cols) */}
          <div className="md:col-span-3 grid grid-cols-3 gap-2 text-xs font-mono tabular-nums">
            <div>
              <span className="text-content-muted block">
                {isZh ? '参考现价' : 'Ref Px'}{' '}
                {item.ref_price_session && (
                  <span className="text-brand">
                    [{item.ref_price_session === 'OVERNIGHT_23_5'
                      ? '23/5 ON'
                      : item.ref_price_session === 'PRE_MARKET'
                      ? 'PRE'
                      : item.ref_price_session === 'AFTER_HOURS'
                      ? 'AH'
                      : 'CLS'}]
                  </span>
                )}
              </span>
              <span className="font-semibold text-content-primary">
                {item.ref_price.toFixed(2)} {item.currency}
              </span>
            </div>
            <div>
              <span className="text-content-muted block">{isZh ? '隔夜总跳空' : 'Gap / σ'}</span>
              <span className={`font-semibold ${gapColor}`}>
                {item.overnight_gap_pct >= 0 ? '+' : ''}
                {item.overnight_gap_pct.toFixed(2)}% ({item.gap_sigma}σ)
              </span>
            </div>
            <div>
              <span className="text-content-muted block">{isZh ? '盘后 / 盘前' : 'AH / PM'}</span>
              <span className="text-content-secondary">
                {item.after_hours_change_pct >= 0 ? '+' : ''}
                {item.after_hours_change_pct.toFixed(1)}% / {item.pre_market_change_pct >= 0 ? '+' : ''}
                {item.pre_market_change_pct.toFixed(1)}%
              </span>
            </div>
          </div>

          {/* Visual Expected Range Envelope (4 cols) */}
          <div className="md:col-span-4">
            <div className="flex items-center justify-between text-xs text-content-muted mb-1">
              <span>
                {isZh ? '预测区间 (±1σ' : 'Expected (±1σ'}{' '}
                <span className="font-mono">±{item.em_1sigma_pct}%</span>)
              </span>
              {item.falsification_floor && (
                <span className="font-mono text-brand">
                  {isZh ? '底线' : 'Floor'} {item.falsification_floor.toFixed(2)}
                </span>
              )}
            </div>
            {renderRangeBar(item)}
          </div>

          {/* Status Flag & Expand (2 cols) */}
          <div className="md:col-span-2 flex items-center justify-between md:justify-end gap-2">
            <span className={getStatusBadgeClass(item.status_flag)}>
              {isZh ? item.status_label_zh : item.status_label_en}
            </span>
            {isExpanded ? (
              <ChevronUp className="w-4 h-4 text-content-muted shrink-0" />
            ) : (
              <ChevronDown className="w-4 h-4 text-content-muted shrink-0" />
            )}
          </div>
        </div>

        {/* Expanded Technical & Liquidity Matrix */}
        {isExpanded && (
          <div className="px-4 pb-4 pt-3 border-t border-border-subtle bg-surface-subtle/50 space-y-3">
            <div className="grid grid-cols-2 sm:grid-cols-4 md:grid-cols-6 gap-3 text-xs font-mono">
              <div>
                <span className="text-content-muted block">{isZh ? '昨收 (16:00)' : 'Prior Close'}</span>
                <span className="font-semibold text-content-primary">{item.prior_close.toFixed(2)}</span>
              </div>
              <div>
                <span className="text-content-muted block">{isZh ? '昨高 / 昨低' : 'Prior H / L'}</span>
                <span className="text-content-primary">
                  {item.prior_day_high?.toFixed(2) ?? '--'} / {item.prior_day_low?.toFixed(2) ?? '--'}
                </span>
              </div>
              <div>
                <span className="text-content-muted block">{isZh ? '隔夜高 / 低' : 'PM High / Low'}</span>
                <span className="text-content-primary">
                  {item.pre_market_high?.toFixed(2) ?? '--'} / {item.pre_market_low?.toFixed(2) ?? '--'}
                </span>
              </div>
              <div>
                <span className="text-content-muted block">VAH / POC / VAL</span>
                <span className="text-content-primary">
                  {item.vah?.toFixed(2) ?? '--'} / {item.poc?.toFixed(2) ?? '--'} / {item.val?.toFixed(2) ?? '--'}
                </span>
              </div>
              <div>
                <span className="text-content-muted block">ATR-14 / RVol20</span>
                <span className="text-content-primary">
                  {item.atr_14.toFixed(2)} / {item.rvol_20_pct.toFixed(1)}%
                </span>
              </div>
              <div>
                <span className="text-content-muted block">5D VWAP</span>
                <span className="text-content-primary">{item.vwap_5d?.toFixed(2) ?? '--'}</span>
              </div>
            </div>

            <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-border-subtle text-xs">
              <div className="text-content-muted font-mono">
                {item.next_earnings_date
                  ? `${isZh ? '下次财报日' : 'Next Earnings'}: ${item.next_earnings_date}`
                  : isZh
                  ? '近期无财报日期'
                  : 'No imminent earnings date'}
                {item.target_sell_price ? ` · ${isZh ? '止盈目标' : 'Profit Target'}: ${item.target_sell_price.toFixed(2)}` : ''}
              </div>
              {isPinnedPrimary ? (
                <button
                  type="button"
                  onClick={onOpenEodKanban}
                  className="px-3 py-1 bg-surface border border-border-subtle hover:border-brand text-brand rounded-[4px] font-medium flex items-center gap-1 cursor-pointer"
                >
                  <span>{isZh ? '查看尾盘看板执行指令' : 'Open EOD Kanban'}</span>
                  <ArrowUpRight className="w-3.5 h-3.5" />
                </button>
              ) : (
                <button
                  type="button"
                  onClick={() => onSelectTicker(item.symbol)}
                  className="px-3 py-1 bg-surface border border-border-subtle hover:border-brand text-brand rounded-[4px] font-medium flex items-center gap-1 cursor-pointer"
                >
                  <span>{isZh ? '进入个股深度研报' : 'Open Deep-Dive'}</span>
                  <ArrowUpRight className="w-3.5 h-3.5" />
                </button>
              )}
            </div>
          </div>
        )}
      </div>
    );
  };

  return (
    <section className="prism-card p-5 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3 pb-3 border-b-2 border-border-ink">
        <div className="space-y-1">
          <div className="flex items-center gap-2">
            <Target className="w-4 h-4 text-brand" />
            <h2 className="text-base font-semibold text-content-primary font-editorial">
              {isZh
                ? 'TQQQ 与持仓股票日内预测区间 (盘后/盘前变动追踪)'
                : 'TQQQ & Holdings Intraday Range Predictor'}
            </h2>
          </div>
          <p className="text-xs text-content-muted font-editorial">
            <BilingualHoverCard termKey="DPMR_Range">
              <span className="underline decoration-dotted cursor-help">
                {isZh ? 'DPMR 波动包络线' : 'DPMR Volatility Envelope'}
              </span>
            </BilingualHoverCard>
            {' · '}
            <BilingualHoverCard termKey="Gap_Sigma">
              <span className="underline decoration-dotted cursor-help">
                {isZh ? 'Gap σ 跳空消耗比' : 'Gap Sigma Burn'}
              </span>
            </BilingualHoverCard>
            {' · '}
            <BilingualHoverCard termKey="VXN_Expected_Move">
              <span className="underline decoration-dotted cursor-help">
                {isZh ? '^VXN 期权隐含波幅' : '^VXN Implied Move'}
              </span>
            </BilingualHoverCard>
            {' — '}
            {isZh ? '点击任意一行展开 VAH/POC/VAL 与隔夜高低点明细' : 'Click any row to inspect VAH/POC/VAL & overnight levels'}
          </p>
        </div>

        {eodRegimeHint && (
          <button
            type="button"
            onClick={onOpenEodKanban}
            className="px-3 py-1.5 bg-surface-subtle hover:bg-surface border border-border-subtle hover:border-brand rounded-[4px] text-xs font-mono text-content-primary transition-colors cursor-pointer"
          >
            {isZh ? '尾盘策略当前配比: ' : 'EOD Regime: '}
            <span className="font-semibold text-brand">
              {eodRegimeHint.target_long_pct ?? 0}% {eodRegimeHint.primary_etf ?? primaryEtf?.symbol ?? 'QLD'}
              {(eodRegimeHint.target_gold_pct ?? 0) > 0
                ? ` / ${eodRegimeHint.target_gold_pct}% ${eodRegimeHint.gold_etf ?? 'GLD'}`
                : ''}
              {' / '}
              {eodRegimeHint.target_cash_pct ?? 100}% {eodRegimeHint.cash_etf ?? 'Cash'}
            </span>
          </button>
        )}
      </div>

      {/* Primary Leveraged ETF (TQQQ / TQQQ.TO) */}
      {primaryEtf && <div className="space-y-2">{renderAssetRow(primaryEtf, true)}</div>}

      {/* Holdings-Only Ledger */}
      <div className="space-y-2.5 pt-2">
        <div className="flex items-center justify-between text-xs">
          <span className="font-semibold uppercase tracking-wider text-content-muted">
            {isZh
              ? `当前持仓股票 (${holdings.length} 只 HOLDING)`
              : `Portfolio Holdings (${holdings.length} Active)`}
          </span>
          <span className="text-xs text-content-muted font-editorial">
            {isZh ? '仅跟踪已持仓 (HOLDING) 标的，含证伪底线与财报预警' : 'Strictly HOLDING positions with Falsification Floor & Earnings alerts'}
          </span>
        </div>

        {holdings.length === 0 ? (
          <div className="p-5 rounded-[4px] border border-border-subtle bg-surface-subtle flex flex-col sm:flex-row items-start sm:items-center justify-between gap-3">
            <div className="flex items-start gap-2.5">
              <AlertTriangle className="w-4 h-4 text-warning-text mt-0.5 shrink-0" />
              <div className="text-xs space-y-0.5">
                <p className="font-semibold text-content-primary">
                  {isZh ? '暂无 HOLDING 持仓股票' : 'No Active HOLDING Positions Tracked'}
                </p>
                <p className="text-content-secondary font-editorial">
                  {isZh
                    ? '在「自选与预警」中将已买入股票标记为 HOLDING 持仓后，盘前汇总将自动预测其日内区间并监控证伪底线与财报。'
                    : 'Promote owned stocks to HOLDING in Watchlist & Alerts to track their after-hours gaps, predicted intraday ranges, and falsification floors here.'}
                </p>
              </div>
            </div>
            <button
              type="button"
              onClick={onOpenWatchlist}
              className="px-3.5 py-1.5 bg-brand hover:bg-brand-hover text-white rounded-[4px] text-xs font-medium cursor-pointer shrink-0"
            >
              {isZh ? '前往自选与持仓管理' : 'Manage Holdings'}
            </button>
          </div>
        ) : (
          <div className="space-y-2">{holdings.map((h) => renderAssetRow(h, false))}</div>
        )}
      </div>
    </section>
  );
};
