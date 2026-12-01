import React from 'react';
import { Globe } from 'lucide-react';
import { BilingualHoverCard } from '../BilingualHoverCard';
import { TooBusyCrossBorderDuet, TooBusyEquivalentEtfMatrix } from '../../types';

interface CrossBorderAndMatrixProps {
  duetData?: TooBusyCrossBorderDuet | null;
  etfMatrix?: TooBusyEquivalentEtfMatrix;
  usdCapInput: string;
  cadCapInput: string;
  onChangeUsdCap: (val: string) => void;
  onChangeCadCap: (val: string) => void;
  onSubmitDuet: (e: React.FormEvent) => void;
  duetLoading: boolean;
  isZh: boolean;
}

/**
 * Side-by-side Cross-Border Two-Account Barbell Calculator (US 3x Dual USD + CA 2x Long-Only CAD)
 * and the 5-Family Equivalent ETF Matrix explaining structural US vs. Canada constraints.
 */
export const TooBusyCrossBorderAndMatrix: React.FC<CrossBorderAndMatrixProps> = ({
  duetData,
  etfMatrix,
  usdCapInput,
  cadCapInput,
  onChangeUsdCap,
  onChangeCadCap,
  onSubmitDuet,
  duetLoading,
  isZh,
}) => {
  return (
    <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
      {duetData && (
        <div className="lg:col-span-5 prism-card p-6">
          <div className="prism-section-head flex items-start gap-2.5">
            <Globe className="w-4 h-4 text-brand mt-1 shrink-0" />
            <div>
              <h3 className="text-base font-semibold text-content-primary">
                <BilingualHoverCard termKey="CrossBorderBarbell">
                  <span>{isZh ? '美加跨市场双账户联动计算器' : 'US + Canada Cross-Border Barbell Calculator'}</span>
                </BilingualHoverCard>
              </h3>
              <p className="text-xs text-content-muted mt-0.5">
                {isZh
                  ? '美元账户负责 3倍双向攻击 (含 SQQQ)，加元账户负责 2倍零换汇稳健防守'
                  : 'US pod runs 3x Dual Attack (USD, 0% FX); CA pod runs 2x Long-Only (CAD, 0% FX)'}
              </p>
            </div>
          </div>

          <form onSubmit={onSubmitDuet} className="grid grid-cols-3 gap-2.5 items-end mb-5 text-xs">
            <div>
              <label className="block text-xs font-medium text-content-secondary mb-1">
                {isZh ? '美元账户资金 ($ USD)' : 'US Account ($ USD)'}
              </label>
              <input
                type="number"
                min="0"
                step="100"
                value={usdCapInput}
                onChange={(e) => onChangeUsdCap(e.target.value)}
                className="w-full bg-surface border border-border-subtle rounded px-2.5 py-2 font-mono font-medium text-content-primary"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-content-secondary mb-1">
                {isZh ? '加元账户资金 ($ CAD)' : 'CA Account ($ CAD)'}
              </label>
              <input
                type="number"
                min="0"
                step="100"
                value={cadCapInput}
                onChange={(e) => onChangeCadCap(e.target.value)}
                className="w-full bg-surface border border-border-subtle rounded px-2.5 py-2 font-mono font-medium text-content-primary"
              />
            </div>
            <button
              type="submit"
              disabled={duetLoading}
              className="py-2 px-3 bg-brand hover:bg-brand-hover text-white rounded text-xs font-medium cursor-pointer transition-colors"
            >
              {duetLoading ? '...' : (isZh ? '联动试算' : 'Calculate')}
            </button>
          </form>

          <div className="divide-y divide-border-subtle border-t border-border-subtle text-xs">
            {duetData.usd_pod && (
              <div className="py-3.5">
                <div className="flex items-center justify-between gap-2 font-semibold text-content-primary">
                  <span className="flex items-center gap-1.5">
                    <span className="prism-badge-brand text-xs">US POD</span>
                    <span>{isZh ? duetData.usd_pod.role_zh : duetData.usd_pod.role_en}</span>
                  </span>
                  <span className="font-mono text-brand-text">
                    {isZh ? duetData.usd_pod.allocation_summary_zh : duetData.usd_pod.allocation_summary_en}
                  </span>
                </div>
                <p className="text-xs text-content-secondary mt-1.5 leading-relaxed">
                  {isZh ? duetData.usd_pod.rationale_zh : duetData.usd_pod.rationale_en}
                </p>
              </div>
            )}

            {duetData.cad_pod && (
              <div className="py-3.5">
                <div className="flex items-center justify-between gap-2 font-semibold text-content-primary">
                  <span className="flex items-center gap-1.5">
                    <span className="prism-badge-positive text-xs">CA POD</span>
                    <span>{isZh ? duetData.cad_pod.role_zh : duetData.cad_pod.role_en}</span>
                  </span>
                  <span className="font-mono text-positive-text">
                    {isZh ? duetData.cad_pod.allocation_summary_zh : duetData.cad_pod.allocation_summary_en}
                  </span>
                </div>
                <p className="text-xs text-content-secondary mt-1.5 leading-relaxed">
                  {isZh ? duetData.cad_pod.rationale_zh : duetData.cad_pod.rationale_en}
                </p>
              </div>
            )}

            {duetData.blended_summary && (
              <div className="pt-3.5 space-y-1.5">
                <div className="flex flex-wrap items-center justify-between gap-2 font-mono text-xs font-medium text-content-primary">
                  <span>Bull Cap: {duetData.blended_summary.effective_bull_leverage}</span>
                  <span>Bear Short: {duetData.blended_summary.effective_bear_leverage}</span>
                  <span className="text-brand font-semibold">
                    Today: {duetData.blended_summary.today_effective_leverage}
                  </span>
                </div>
                <p className="text-xs text-content-secondary leading-relaxed">
                  {isZh ? duetData.blended_summary.synergy_note_zh : duetData.blended_summary.synergy_note_en}
                </p>
              </div>
            )}
          </div>
        </div>
      )}

      {etfMatrix && (
        <div className="lg:col-span-7 prism-card p-6">
          <div className="prism-section-head">
            <h3 className="text-base font-semibold text-content-primary">
              {isZh ? '5 大同类可替代 ETF 家族与美加市场制度差异' : '5 Equivalent ETF Families & US vs. Canada Structural Differences'}
            </h3>
            <p className="text-xs text-content-muted mt-0.5">
              {isZh ? '除了 TQQQ / SQQQ / SGOV 之外的合法同等替代方案' : 'Alternative index/sector ETFs & why Canada behaves differently than US markets'}
            </p>
          </div>

          <div className="overflow-x-auto mb-5">
            <table className="w-full text-left text-xs border-collapse">
              <thead>
                <tr className="border-b border-border-strong text-content-muted font-mono font-medium">
                  <th className="py-2 pr-2">{isZh ? '指数家族' : 'Index Family'}</th>
                  <th className="py-2 pr-2">{isZh ? '杠杆/货币' : 'Lev / CCY'}</th>
                  <th className="py-2 pr-2">{isZh ? '做多 ETF' : 'Long'}</th>
                  <th className="py-2 pr-2">{isZh ? '反向/防御' : 'Short / Cash'}</th>
                  <th className="py-2">{isZh ? '适用场景' : 'Beginner Guidance'}</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border-subtle">
                {etfMatrix.families.map((fam) => (
                  <tr key={fam.family_id} className="hover:bg-surface-subtle/60">
                    <td className="py-2.5 pr-2 font-medium text-content-primary">{isZh ? fam.index_name_zh : fam.index_name_en}</td>
                    <td className="py-2.5 pr-2 font-mono text-content-secondary">{fam.leverage} ({fam.currency})</td>
                    <td className="py-2.5 pr-2 font-mono font-semibold text-positive-text">{fam.long_etf}</td>
                    <td className="py-2.5 pr-2 font-mono text-content-primary">{fam.short_etf} / {fam.cash_etf}</td>
                    <td className="py-2.5 text-content-secondary">{isZh ? fam.best_for_zh : fam.best_for_en}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-3 pt-2 border-t border-border-subtle">
            {etfMatrix.us_vs_canada_differences.map((diff, idx) => (
              <div key={diff.id || idx} className="p-3.5 rounded bg-surface-subtle border border-border-subtle text-xs">
                <div className="font-semibold text-content-primary mb-1">{isZh ? diff.title_zh : diff.title_en}</div>
                <p className="text-xs text-content-secondary leading-relaxed">{isZh ? diff.detail_zh : diff.detail_en}</p>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
};
