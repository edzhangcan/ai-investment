import React from 'react';
import { Globe, Activity, Layers } from 'lucide-react';
import { GlobalMarketQuote, SessionSliceSummary } from '../../types';
import { BilingualHoverCard } from '../BilingualHoverCard';

interface PreMarketGlobalPulseProps {
  asia: GlobalMarketQuote[];
  europe: GlobalMarketQuote[];
  crossAssets: GlobalMarketQuote[];
  nqSessions: SessionSliceSummary;
  isZh: boolean;
}

export const PreMarketGlobalPulse: React.FC<PreMarketGlobalPulseProps> = ({
  asia,
  europe,
  crossAssets,
  nqSessions,
  isZh,
}) => {
  const renderIndexGrid = (title: string, items: GlobalMarketQuote[]) => (
    <div className="space-y-2">
      <div className="text-xs font-semibold uppercase tracking-wider text-content-muted">
        {title}
      </div>
      <div className="divide-y divide-border-subtle border border-border-subtle rounded-[4px] bg-surface">
        {items.map((item) => {
          const chg = item.change_pct;
          const colorCls =
            chg > 0 ? 'text-positive' : chg < 0 ? 'text-brand' : 'text-content-muted';
          return (
            <div
              key={item.symbol}
              className="px-3 py-2 flex items-center justify-between gap-2 text-xs"
            >
              <div className="min-w-0">
                <span className="font-medium text-content-primary">
                  {isZh ? item.name_zh : item.name_en}
                </span>
                <span className="ml-1.5 font-mono text-content-muted">{item.symbol}</span>
              </div>
              <div className="flex items-center gap-3 font-mono tabular-nums shrink-0">
                <span className="text-content-secondary">{item.price.toLocaleString()}</span>
                <span className={`font-semibold w-16 text-right ${colorCls}`}>
                  {chg >= 0 ? '+' : ''}
                  {chg.toFixed(2)}%
                </span>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );

  const vp = nqSessions.volume_profile;
  const sessionRows = [
    {
      label: isZh ? '亚洲盘 (18:00–03:00 ET)' : 'Asia Session (18:00–03:00 ET)',
      box: nqSessions.asia,
    },
    {
      label: isZh ? '欧洲盘 (03:00–08:00 ET)' : 'Europe / London (03:00–08:00 ET)',
      box: nqSessions.europe,
    },
    {
      label: isZh ? '美盘盘前 (08:00–09:30 ET)' : 'US Pre-Market (08:00–09:30 ET)',
      box: nqSessions.us_pre,
    },
  ];

  return (
    <section className="grid grid-cols-1 lg:grid-cols-12 gap-5">
      {/* Left 7 Cols: Asia + Europe Markets & NQ=F 3-Session Handoff */}
      <div className="lg:col-span-7 prism-card p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2 pb-3 border-b-2 border-border-ink">
          <div className="flex items-center gap-2">
            <Globe className="w-4 h-4 text-brand" />
            <h2 className="text-base font-semibold text-content-primary font-editorial">
              {isZh
                ? '北美盘后全球市场表现 (亚洲 & 欧洲股市 + NQ=F 时段交接)'
                : 'Overnight Global Markets (Asia & Europe + NQ=F Session Handoff)'}
            </h2>
          </div>
          <span className="prism-badge-neutral font-mono">{nqSessions.sweep_status}</span>
        </div>

        {/* Asia + Europe Tables */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {renderIndexGrid(isZh ? '亚太主要股指 (含半导体领先指标)' : 'Asia-Pacific Indices', asia)}
          {renderIndexGrid(isZh ? '欧洲主要股指' : 'European Indices', europe)}
        </div>

        {/* NQ=F Overnight Session Timeline + Volume Profile */}
        <div className="pt-3 border-t border-border-subtle space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-1.5 text-xs font-semibold text-content-primary">
              <Layers className="w-3.5 h-3.5 text-brand" />
              <span>{isZh ? 'NQ=F 三时段高低点扫荡与筹码结构' : 'NQ=F 3-Session Ranges & Volume Profile'}</span>
            </div>
            <BilingualHoverCard termKey="Volume_Profile_POC">
              <span className="text-xs font-mono text-content-muted underline decoration-dotted cursor-help">
                POC {vp.poc ?? '--'} · VAH {vp.vah ?? '--'} · VAL {vp.val ?? '--'} · VWAP {vp.vwap_5d ?? '--'}
              </span>
            </BilingualHoverCard>
          </div>

          <p className="text-xs text-content-secondary font-editorial">
            {isZh ? nqSessions.sweep_label_zh : nqSessions.sweep_label_en}
          </p>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5 text-xs font-mono">
            {sessionRows.map((row) => {
              const chg = row.box.change_pct;
              const cls = chg > 0 ? 'text-positive' : chg < 0 ? 'text-brand' : 'text-content-muted';
              return (
                <div
                  key={row.label}
                  className="p-3 rounded-[4px] border border-border-subtle bg-surface-subtle space-y-1"
                >
                  <span className="text-content-muted block">{row.label}</span>
                  <div className={`text-sm font-semibold ${cls}`}>
                    {chg >= 0 ? '+' : ''}
                    {chg.toFixed(2)}%
                  </div>
                  <div className="text-content-secondary">
                    H {row.box.high?.toLocaleString() ?? '--'} / L {row.box.low?.toLocaleString() ?? '--'}
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      </div>

      {/* Right 5 Cols: US Index Futures, Vol & Cross-Asset Liquidity Matrix */}
      <div className="lg:col-span-5 prism-card p-5 space-y-4">
        <div className="flex items-center justify-between gap-2 pb-3 border-b-2 border-border-ink">
          <div className="flex items-center gap-2">
            <Activity className="w-4 h-4 text-brand" />
            <h2 className="text-base font-semibold text-content-primary font-editorial">
              {isZh ? '美股期指、波动率与跨资产流动性' : 'US Futures & Cross-Asset Pulse'}
            </h2>
          </div>
        </div>

        <div className="divide-y divide-border-subtle border border-border-subtle rounded-[4px] bg-surface">
          {crossAssets.map((asset) => {
            const chg = asset.change_pct;
            // For Vol / Yields / DXY, spikes can be headwinds; keep crisp positive/brand numeric clarity
            const isVolOrRate = asset.category === 'VOL' || asset.symbol === '^TNX' || asset.symbol === 'DX-Y.NYB';
            const colorCls = isVolOrRate
              ? chg > 0.5
                ? 'text-brand'
                : chg < -0.5
                ? 'text-positive'
                : 'text-content-secondary'
              : chg > 0
              ? 'text-positive'
              : chg < 0
              ? 'text-brand'
              : 'text-content-muted';

            return (
              <div
                key={asset.symbol}
                className="px-3 py-2 flex items-center justify-between gap-2 text-xs"
              >
                <div className="min-w-0">
                  <span className="font-medium text-content-primary">
                    {isZh ? asset.name_zh : asset.name_en}
                  </span>
                  <span className="ml-1.5 font-mono text-content-muted">{asset.symbol}</span>
                </div>
                <div className="flex items-center gap-3 font-mono tabular-nums shrink-0">
                  <span className="text-content-primary font-medium">
                    {asset.price.toLocaleString()}
                  </span>
                  <span className={`font-semibold w-16 text-right ${colorCls}`}>
                    {chg >= 0 ? '+' : ''}
                    {chg.toFixed(2)}%
                  </span>
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </section>
  );
};
