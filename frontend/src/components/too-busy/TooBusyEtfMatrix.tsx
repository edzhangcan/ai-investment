import React from 'react';
import { Globe2 } from 'lucide-react';
import { TooBusyEquivalentEtfMatrix } from '../../types';

interface EtfMatrixFooterProps {
  matrix?: TooBusyEquivalentEtfMatrix | null;
  isZh: boolean;
}

/**
 * Static reference section anchored at the bottom of the EOD Kanban screen:
 * Comparable US & Canada ETF families and structural US vs. Canada differences.
 */
export const TooBusyEtfMatrixFooter: React.FC<EtfMatrixFooterProps> = ({ matrix, isZh }) => {
  if (!matrix) return null;

  return (
    <div className="prism-card p-6 space-y-5">
      <div className="prism-section-head flex items-start gap-2.5">
        <Globe2 className="w-4 h-4 text-brand mt-1 shrink-0" />
        <div>
          <h3 className="text-base font-semibold text-content-primary">
            {isZh
              ? '参考资料：5大等价 ETF 标的矩阵与美加结构性规则差异'
              : 'Reference Guide: Equivalent ETF Families & US vs. Canada Structural Differences'}
          </h3>
          <p className="text-xs text-content-muted mt-0.5">
            {isZh
              ? '静态跨市场标的对标与税务/流动性差异说明（加拿大 BetaPro 已提供原生加元 3倍 TQQQ.TO / SQQQ.TO 与 2倍 QQU.TO / QQD.TO）'
              : 'Static vehicle reference across US USD and Canada CAD accounts (BetaPro provides native 3x CAD TQQQ.TO / SQQQ.TO alongside 2x QQU.TO / QQD.TO).'}
          </p>
        </div>
      </div>

      <div className="overflow-x-auto rounded border border-border-subtle">
        <table className="min-w-full text-xs text-left">
          <thead className="bg-surface-subtle text-content-secondary border-b border-border-subtle font-medium">
            <tr>
              <th className="py-2.5 px-3">{isZh ? '基准指数 / 市场' : 'Benchmark Index'}</th>
              <th className="py-2.5 px-3">{isZh ? '做多 / 做空 ETF' : 'Long / Short ETF'}</th>
              <th className="py-2.5 px-3">{isZh ? '避险现金盾' : 'Cash Shield'}</th>
              <th className="py-2.5 px-3">{isZh ? '适用场景说明' : 'Suitability'}</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-border-subtle bg-surface">
            {matrix.families.map((fam) => (
              <tr key={fam.family_id} className="hover:bg-surface-subtle transition-colors">
                <td className="py-2.5 px-3 font-medium text-content-primary whitespace-nowrap">
                  <div>{isZh ? fam.index_name_zh : fam.index_name_en}</div>
                  <div className="text-xs font-mono text-content-muted">{fam.leverage} · {fam.market} ({fam.currency})</div>
                </td>
                <td className="py-2.5 px-3 font-mono font-medium">
                  <div className="text-positive-text">{fam.long_etf}</div>
                  <div className="text-brand-text">{fam.short_etf}</div>
                </td>
                <td className="py-2.5 px-3 font-mono text-content-secondary font-medium">{fam.cash_etf}</td>
                <td className="py-2.5 px-3 text-content-secondary leading-relaxed">
                  {isZh ? fam.best_for_zh : fam.best_for_en}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
        {matrix.us_vs_canada_differences.map((diff) => (
          <div key={diff.id} className="p-3.5 rounded bg-surface-subtle border border-border-subtle text-xs">
            <div className="font-semibold text-content-primary mb-1">
              {isZh ? diff.title_zh : diff.title_en}
            </div>
            <p className="text-content-secondary leading-relaxed">
              {isZh ? diff.detail_zh : diff.detail_en}
            </p>
          </div>
        ))}
      </div>
    </div>
  );
};
