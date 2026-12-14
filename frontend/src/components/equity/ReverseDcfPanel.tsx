import React, { useState } from 'react';
import { AlertTriangle, Calculator, CheckCircle2, ChevronDown, ChevronUp, Table } from 'lucide-react';
import { BilingualHoverCard } from '../BilingualHoverCard';
import { useLanguage } from '../../context/LanguageContext';

export interface ReverseDcfPanelProps {
  reverseDcf: any;
}

export const ReverseDcfPanel: React.FC<ReverseDcfPanelProps> = ({ reverseDcf }) => {
  const { t, language } = useLanguage();
  const [showMatrix, setShowMatrix] = useState(false);
  return (
    <>
      {/* Reverse-DCF Implied 10Y Earnings Growth & Formula Deconstruction */}
      {reverseDcf && reverseDcf.current_pe > 0 && (
        <div className="mt-5 pt-4 border-t border-border-subtle">
          <div className="flex flex-col md:flex-row items-start md:items-center justify-between gap-2 mb-3">
            <div className="flex items-center gap-2 flex-wrap">
              <span className="text-sm font-semibold text-content-primary flex items-center gap-1.5">
                <Calculator className="w-4 h-4 text-brand" />
                <BilingualHoverCard termKey="ReverseDCF">
                  {t.impliedCeilingTitle}
                </BilingualHoverCard>
              </span>
              <span className="prism-badge-neutral text-xs">
                E₀ × (E₁₀/E₀) = E₁₀
              </span>
            </div>

            <button
              onClick={() => setShowMatrix(!showMatrix)}
              className="text-xs font-medium text-brand hover:underline flex items-center gap-1 cursor-pointer"
            >
              <Table className="w-3.5 h-3.5" />
              <span>{showMatrix ? (language === 'zh' ? '收起敏感度矩阵' : 'Hide Sensitivity Matrix') : (language === 'zh' ? '展开 10Y 敏感度矩阵' : 'Show 10Y Sensitivity Matrix')}</span>
              {showMatrix ? <ChevronUp className="w-3 h-3" /> : <ChevronDown className="w-3 h-3" />}
            </button>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5 mb-3">
            <div className="prism-surface-subtle p-3">
              <div className="text-xs text-content-muted font-medium flex items-center gap-1">
                <BilingualHoverCard termKey="EarningsExpansionMultiple">
                  <span>{language === 'zh' ? '10年利润扩张倍数 (E₁₀/E₀)' : '10Y Earnings Multiple (E₁₀/E₀)'}</span>
                </BilingualHoverCard>
              </div>
              <div className="text-sm font-semibold text-brand font-mono mt-1">
                {reverseDcf.implied_10y_ceiling_multiple}x
              </div>
              <span className="text-xs font-mono text-content-muted block mt-0.5">
                {language === 'zh' ? '10%折现率倒推' : 'Implied at 10% hurdle'}
              </span>
            </div>

            <div className="prism-surface-subtle p-3">
              <div className="text-xs text-content-muted font-medium flex items-center gap-1">
                <BilingualHoverCard termKey="ImpliedProfit">
                  <span>{language === 'zh' ? '10年后目标年净利 (E₁₀)' : 'Target Year-10 Profit (E₁₀)'}</span>
                </BilingualHoverCard>
              </div>
              <div className="text-sm font-semibold text-content-primary font-mono mt-1">
                {reverseDcf.implied_10y_profit_usd
                  ? `$${(reverseDcf.implied_10y_profit_usd / 1e9).toFixed(1)}B`
                  : 'N/A'}
              </div>
              <span className="text-xs text-content-muted block mt-0.5">
                {language === 'zh' ? '支撑当前现价所需' : 'Required to sustain price'}
              </span>
            </div>

            <div className="prism-surface-subtle p-3">
              <div className="text-xs text-content-muted font-medium">
                {language === 'zh' ? '隐含10年年化增速' : 'Implied 10Y CAGR'}
              </div>
              <div className="text-sm font-semibold text-content-primary font-mono mt-1">
                +{(((reverseDcf.implied_10y_ceiling_multiple ** 0.10) - 1.0) * 100).toFixed(1)}% / yr
              </div>
              <span className="text-xs text-content-muted block mt-0.5">
                {language === 'zh' ? '连续10年复合' : '10 consecutive years'}
              </span>
            </div>

            <div className="prism-surface-subtle p-3">
              <div className="text-xs text-content-muted font-medium">
                {language === 'zh' ? '叙事常识检验' : 'Narrative Reality Check'}
              </div>
              <div className="text-xs font-semibold mt-1">
                {reverseDcf.is_prosperity_trap ? (
                  <span className="text-warning-text flex items-center gap-1">
                    <AlertTriangle className="w-3.5 h-3.5 shrink-0" />
                    <span>{language === 'zh' ? '高风险 (完美定价)' : 'Priced for Perfection'}</span>
                  </span>
                ) : (
                  <span className="text-positive flex items-center gap-1">
                    <CheckCircle2 className="w-3.5 h-3.5 shrink-0" />
                    <span>{language === 'zh' ? '预期合理 (具备边际)' : 'Credible Expectation'}</span>
                  </span>
                )}
              </div>
              <span className="text-xs text-content-muted block mt-0.5">
                {reverseDcf.is_prosperity_trap ? (language === 'zh' ? '防范估值压缩' : 'Risk of multiple collapse') : (language === 'zh' ? '无天花板透支' : 'No terminal ceiling trap')}
              </span>
            </div>
          </div>

          <p className="p-3 rounded bg-surface-subtle border border-border-subtle text-xs md:text-sm text-content-secondary leading-relaxed">
            <strong className="font-semibold text-content-primary mr-1">
              {language === 'zh' ? '指标透视说明：' : 'Valuation Insight:'}
            </strong>
            {t.reverseDcfHelpText}
          </p>

          {showMatrix && reverseDcf.matrix && reverseDcf.matrix.length > 0 && (
            <div className="overflow-x-auto mt-3 rounded border border-border-subtle bg-surface-subtle p-3.5">
              <p className="text-xs text-content-secondary mb-2.5">
                {language === 'zh'
                  ? '透视叙事矩阵：在不同折现率 (r) 与 10年利润扩张倍数 (M) 下，当前估值所对应的合理动态市盈率 (Fair Dynamic P/E)。'
                  : 'Narrative Penetration Matrix: Fair Dynamic P/E implied across required hurdle rates (r) and 10-year earnings expansion multiples (M).'}
              </p>
              <table className="w-full text-xs text-left">
                <thead>
                  <tr className="border-b border-border-strong text-content-muted font-mono">
                    <th className="py-1.5 px-2 font-medium">Discount Rate (r)</th>
                    <th className="py-1.5 px-2 font-medium">1.5x</th>
                    <th className="py-1.5 px-2 font-medium">2.0x</th>
                    <th className="py-1.5 px-2 font-medium">3.0x</th>
                    <th className="py-1.5 px-2 font-medium">5.0x</th>
                    <th className="py-1.5 px-2 font-medium">8.0x</th>
                    <th className="py-1.5 px-2 font-medium">10.0x</th>
                  </tr>
                </thead>
                <tbody>
                  {[8.0, 9.0, 10.0, 11.0, 12.0].map((rRate) => {
                    const rowCells = reverseDcf.matrix.filter((c: any) => Math.abs(c.discount_rate_pct - rRate) < 0.1);
                    return (
                      <tr key={rRate} className="border-b border-border-subtle hover:bg-surface">
                        <td className="py-1.5 px-2 font-semibold text-content-primary font-mono">{rRate}%</td>
                        {[1.5, 2.0, 3.0, 5.0, 8.0, 10.0].map((mMult) => {
                          const cell = rowCells.find((c: any) => Math.abs(c.ceiling_multiple - mMult) < 0.1);
                          return (
                            <td key={mMult} className="py-1.5 px-2 font-mono text-content-secondary">
                              {cell ? `${cell.fair_pe}x` : '-'}
                            </td>
                          );
                        })}
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

    </>
  );
};
