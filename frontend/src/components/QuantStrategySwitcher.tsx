import React from 'react';
import { ShieldCheck, Flame, Layers } from 'lucide-react';
import { QuantStrategyProfile } from '../types';
import { BilingualHoverCard } from './BilingualHoverCard';

export { QUANT_STRATEGY_STORAGE_KEY } from '../constants/quant';

export interface QuantStrategyMeta {
  id: QuantStrategyProfile;
  titleEn: string;
  titleZh: string;
  usTicker: string;
  caTicker: string;
  specEn: string;
  specZh: string;
  cashNoteEn: string;
  cashNoteZh: string;
  recommended?: boolean;
}

export const QUANT_STRATEGY_OPTIONS: ReadonlyArray<QuantStrategyMeta> = [
  {
    id: 'PRISM_SHIELD_2X',
    titleEn: 'Prism Shield 2x v2.0',
    titleZh: '棱镜护盾 2x v2.0',
    usTicker: 'QLD + GLD',
    caTicker: 'QQU.TO + CGL.TO',
    specEn: 'Vol20 · 40% Gold · 40% Hyst · 0d Hold',
    specZh: 'Vol20 降波 · 40% 黄金 · 40%迟滞零锁',
    cashNoteEn: 'Cash: 60%–100% SGOV / CBIL.TO · Immediate >=20% defensive exits',
    cashNoteZh: '现金底仓: 闲置先配至 40% 月度黄金，余下泊入短债 · 止损零延迟平仓',
    recommended: true,
  },
  {
    id: 'TOO_BUSY_3X_GROWTH',
    titleEn: '3x Growth Attack',
    titleZh: '3x 进攻成长',
    usTicker: 'TQQQ + GLD',
    caTicker: 'TQQQ.TO + CGL.TO',
    specEn: 'Vol20 · 35% Gold · High-Beta',
    specZh: 'Vol20 降波 · 35% 黄金 · 高弹性',
    cashNoteEn: 'Cash Reserve: 65%–100% SGOV / CBIL.TO when defensive',
    cashNoteZh: '现金底仓: 闲置先配至 35% 黄金，余下 65%–100% 泊入国债短融',
  },
  {
    id: 'CORE_1X_DEFENSIVE',
    titleEn: '1x Defensive Core',
    titleZh: '1x 稳健基石',
    usTicker: 'QQQ + GLD',
    caTicker: 'QQC.TO + CGL.TO',
    specEn: '1x Spot · 45% Gold · 5d Entry',
    specZh: '1x 现货 · 45% 黄金 · 5日稳仓',
    cashNoteEn: 'Cash Reserve: 55%–100% SGOV / CBIL.TO unleveraged buffer',
    cashNoteZh: '现金底仓: 55%–100% 短债无杠杆稳健安全垫',
  },
  {
    id: 'MULTI_ASSET_1X_CONSERVATIVE',
    titleEn: 'Multi-Asset 1x Conservative',
    titleZh: '多资产 1x 稳健动量',
    usTicker: 'QQQ / SPY / GLD / TLT',
    caTicker: 'QQC.TO / XIC.TO / CGL.TO / ZTL.TO',
    specEn: 'Dual Mom · Vol16 · Cross-Asset',
    specZh: '跨资产双动量 · Vol16 风险平价',
    cashNoteEn: 'Cash: residual sweeps to SGOV / CBIL.TO under VIX backwardation brake',
    cashNoteZh: '现金底仓: 剩余自动泊入短债；VIX 近高远低即刻压降股票敞口',
  },
];

export const getQuantProfileTickers = (
  profile: QuantStrategyProfile,
  market: 'US' | 'CA'
): { longEtf: string; secondaryEtf?: string; shortEtf: string; goldEtf: string; bondEtf?: string; cashEtf: string; leverage: number } => {
  if (profile === 'TOO_BUSY_3X_GROWTH') {
    return market === 'CA'
      ? { longEtf: 'TQQQ.TO', shortEtf: 'SQQQ.TO', goldEtf: 'CGL.TO', cashEtf: 'CBIL.TO', leverage: 3 }
      : { longEtf: 'TQQQ', shortEtf: 'SQQQ', goldEtf: 'GLD', cashEtf: 'SGOV', leverage: 3 };
  }
  if (profile === 'MULTI_ASSET_1X_CONSERVATIVE') {
    return market === 'CA'
      ? { longEtf: 'QQC.TO', secondaryEtf: 'XIC.TO', shortEtf: 'CBIL.TO', goldEtf: 'CGL.TO', bondEtf: 'ZTL.TO', cashEtf: 'CBIL.TO', leverage: 1 }
      : { longEtf: 'QQQ', secondaryEtf: 'SPY', shortEtf: 'SGOV', goldEtf: 'GLD', bondEtf: 'TLT', cashEtf: 'SGOV', leverage: 1 };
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
        <div className="flex flex-wrap items-center gap-2 font-mono text-content-muted">
          <BilingualHoverCard termKey="Vol18_Target">
            <span className="underline decoration-dotted cursor-help">Vol20 / Vol16?</span>
          </BilingualHoverCard>
          <span>·</span>
          <BilingualHoverCard termKey="MinHold_5D">
            <span className="underline decoration-dotted cursor-help">{isZh ? '非对称持仓锁?' : 'Asymmetric Hold?'}</span>
          </BilingualHoverCard>
          <span>·</span>
          <BilingualHoverCard termKey="Cash_Reserve_Waterfall">
            <span className="underline decoration-dotted cursor-help">
              {isZh ? '现金占比逻辑?' : 'Cash % Split?'}
            </span>
          </BilingualHoverCard>
          <span>·</span>
          <span>{market === 'CA' ? 'CAD TFSA / RRSP Native' : 'USD Roth IRA / Margin'}</span>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 gap-2.5">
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
              <div className="text-xs text-content-muted font-editorial">
                {isZh ? opt.cashNoteZh : opt.cashNoteEn}
              </div>
            </button>
          );
        })}
      </div>
    </div>
  );
};
