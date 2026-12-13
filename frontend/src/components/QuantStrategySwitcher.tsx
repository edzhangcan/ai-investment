import React from 'react';
import { ShieldCheck, Flame, Layers } from 'lucide-react';
import { QuantStrategyProfile } from '../types';

export const QUANT_STRATEGY_STORAGE_KEY = 'prism_active_quant_strategy_v1';

export interface QuantStrategyMeta {
  id: QuantStrategyProfile;
  titleEn: string;
  titleZh: string;
  usTicker: string;
  caTicker: string;
  specEn: string;
  specZh: string;
  recommended?: boolean;
}

export const QUANT_STRATEGY_OPTIONS: ReadonlyArray<QuantStrategyMeta> = [
  {
    id: 'PRISM_SHIELD_2X',
    titleEn: 'Prism Shield 2x',
    titleZh: '棱镜护盾 2x',
    usTicker: 'QLD + GLD',
    caTicker: 'QQU.TO + CGL.TO',
    specEn: 'Vol18 · 45% Gold · 5d Min-Hold',
    specZh: 'Vol18 降波 · 45% 黄金 · 5日稳仓',
    recommended: true,
  },
  {
    id: 'TOO_BUSY_3X_GROWTH',
    titleEn: '3x Growth Attack',
    titleZh: '3x 进攻成长',
    usTicker: 'TQQQ + GLD',
    caTicker: 'TQQQ.TO + CGL.TO',
    specEn: 'Vol18 · 35% Gold · High-Beta',
    specZh: 'Vol18 降波 · 35% 黄金 · 高弹性',
  },
  {
    id: 'CORE_1X_DEFENSIVE',
    titleEn: '1x Defensive Core',
    titleZh: '1x 稳健基石',
    usTicker: 'QQQ + GLD',
    caTicker: 'QQC.TO + CGL.TO',
    specEn: '1x Spot · 45% Gold · Low-DD',
    specZh: '1x 现货 · 45% 黄金 · 极低回撤',
  },
];

export const getQuantProfileTickers = (
  profile: QuantStrategyProfile,
  market: 'US' | 'CA'
): { longEtf: string; shortEtf: string; goldEtf: string; cashEtf: string; leverage: number } => {
  if (profile === 'TOO_BUSY_3X_GROWTH') {
    return market === 'CA'
      ? { longEtf: 'TQQQ.TO', shortEtf: 'SQQQ.TO', goldEtf: 'CGL.TO', cashEtf: 'CBIL.TO', leverage: 3 }
      : { longEtf: 'TQQQ', shortEtf: 'SQQQ', goldEtf: 'GLD', cashEtf: 'SGOV', leverage: 3 };
  }
  if (profile === 'CORE_1X_DEFENSIVE') {
    return market === 'CA'
      ? { longEtf: 'QQC.TO', shortEtf: 'CBIL.TO', goldEtf: 'CGL.TO', cashEtf: 'CBIL.TO', leverage: 1 }
      : { longEtf: 'QQQ', shortEtf: 'SGOV', goldEtf: 'GLD', cashEtf: 'SGOV', leverage: 1 };
  }
  return market === 'CA'
    ? { longEtf: 'QQU.TO', shortEtf: 'QQD.TO', goldEtf: 'CGL.TO', cashEtf: 'CBIL.TO', leverage: 2 }
    : { longEtf: 'QLD', shortEtf: 'SQQQ', goldEtf: 'GLD', cashEtf: 'SGOV', leverage: 2 };
};

interface QuantStrategySwitcherProps {
  activeStrategy: QuantStrategyProfile;
  onChangeStrategy: (strategy: QuantStrategyProfile) => void;
  market: 'US' | 'CA';
  isZh: boolean;
}

export const QuantStrategySwitcher: React.FC<QuantStrategySwitcherProps> = ({
  activeStrategy,
  onChangeStrategy,
  market,
  isZh,
}) => {
  return (
    <div className="pt-3 border-t border-border-subtle space-y-2">
      <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
        <span className="font-semibold text-content-primary font-editorial">
          {isZh ? '量化主策略档案 (盘前汇总 <-> 尾盘看板跨页实时同步)' : 'Active Quant Strategy (Synced Across Pre-Market & EOD Kanban)'}
        </span>
        <span className="font-mono text-content-muted">
          {market === 'CA' ? 'CAD TFSA / RRSP Native' : 'USD Roth IRA / Margin'}
        </span>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-2.5">
        {QUANT_STRATEGY_OPTIONS.map((opt) => {
          const isActive = activeStrategy === opt.id;
          const Icon = opt.id === 'PRISM_SHIELD_2X' ? ShieldCheck : opt.id === 'TOO_BUSY_3X_GROWTH' ? Flame : Layers;
          const tickerPair = market === 'CA' ? opt.caTicker : opt.usTicker;

          return (
            <button
              key={opt.id}
              type="button"
              onClick={() => onChangeStrategy(opt.id)}
              aria-pressed={isActive}
              className={`text-left p-3 rounded-[4px] border transition-colors cursor-pointer flex flex-col justify-between gap-1.5 ${
                isActive
                  ? 'border-brand bg-brand-bg/40 ring-1 ring-brand'
                  : 'border-border-subtle bg-surface-subtle hover:border-border-ink'
              }`}
            >
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-1.5 min-w-0">
                  <Icon className={`w-4 h-4 shrink-0 ${isActive ? 'text-brand' : 'text-content-secondary'}`} />
                  <span className="text-xs font-semibold text-content-primary truncate">
                    {isZh ? opt.titleZh : opt.titleEn}
                  </span>
                </div>
                {opt.recommended ? (
                  <span className="prism-badge-positive text-xs font-mono shrink-0">
                    {isZh ? 'TFSA 推荐' : 'TFSA DEFAULT'}
                  </span>
                ) : isActive ? (
                  <span className="prism-badge-brand text-xs font-mono shrink-0">
                    {isZh ? '已激活' : 'ACTIVE'}
                  </span>
                ) : null}
              </div>

              <div className="flex flex-wrap items-center justify-between gap-1 text-xs">
                <span className="font-mono font-medium text-content-primary">{tickerPair}</span>
                <span className="text-content-muted">{isZh ? opt.specZh : opt.specEn}</span>
              </div>
            </button>
          );
        })}
      </div>
    </div>
  );
};
