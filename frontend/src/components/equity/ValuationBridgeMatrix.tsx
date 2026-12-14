import React, { useState } from 'react';
import { Calculator, ChevronDown, ChevronUp, Grid } from 'lucide-react';
import { useLanguage } from '../../context/LanguageContext';

export interface ValuationBridgeMatrixProps {
  pricingData: any;
  currency: string;
}

export const ValuationBridgeMatrix: React.FC<ValuationBridgeMatrixProps> = ({ pricingData, currency }) => {
  const { language } = useLanguage();
  const [showInstitutionalBridge, setShowInstitutionalBridge] = useState(true);
  return (
    <>
      {/* Institutional EV-to-Equity Bridge & 5x5 DCF Sensitivity Heatmap */}
      {(pricingData.bridge || (pricingData.sensitivity_matrix && pricingData.sensitivity_matrix.length > 0)) && (
        <div className="mt-5 pt-4 border-t border-border-subtle">
          <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-2 mb-3">
            <div className="flex items-center gap-2 flex-wrap">
              <Calculator className="w-4 h-4 text-brand" />
              <span className="text-sm font-semibold text-content-primary">
                {language === 'zh' ? '机构级估值桥 (EV-to-Equity) & 5x5 敏感度矩阵' : 'Institutional DCF Bridge & 5x5 Sensitivity Matrix'}
              </span>
              {pricingData.bridge?.dynamic_wacc_used && (
                <span className="prism-badge-brand text-xs">
                  Dynamic WACC: {(pricingData.bridge.dynamic_wacc_used * 100).toFixed(1)}%
                </span>
              )}
            </div>

            <button
              onClick={() => setShowInstitutionalBridge(!showInstitutionalBridge)}
              className="text-xs font-medium text-brand hover:underline flex items-center gap-1 cursor-pointer"
            >
              <Grid className="w-3.5 h-3.5" />
              <span>
                {showInstitutionalBridge
                  ? (language === 'zh' ? '收起估值桥与矩阵' : 'Hide Bridge & Matrix')
                  : (language === 'zh' ? '展开估值桥与矩阵' : 'Show Bridge & Matrix')}
              </span>
              {showInstitutionalBridge ? <ChevronUp className="w-3 h-3" /> : <ChevronDown className="w-3 h-3" />}
            </button>
          </div>

          {showInstitutionalBridge && (
            <div className="space-y-3">
              {/* EV-to-Equity Valuation Bridge Metric Row */}
              {pricingData.bridge && (
                <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-2.5">
                  <div className="prism-surface-subtle p-3">
                    <span className="text-xs text-content-muted block">{language === 'zh' ? '企业价值 (EV)' : 'Enterprise Value'}</span>
                    <span className="text-xs font-semibold text-content-primary font-mono">
                      {pricingData.bridge.enterprise_value >= 1e9
                        ? `$${(pricingData.bridge.enterprise_value / 1e9).toFixed(2)}B`
                        : `$${(pricingData.bridge.enterprise_value / 1e6).toFixed(1)}M`}
                    </span>
                  </div>

                  <div className="prism-surface-subtle p-3">
                    <span className="text-xs text-content-muted block">{language === 'zh' ? '+ 现金储备' : '+ Cash'}</span>
                    <span className="text-xs font-semibold text-positive font-mono">
                      +{pricingData.bridge.plus_cash >= 1e9
                        ? `$${(pricingData.bridge.plus_cash / 1e9).toFixed(2)}B`
                        : `$${(pricingData.bridge.plus_cash / 1e6).toFixed(1)}M`}
                    </span>
                  </div>

                  <div className="prism-surface-subtle p-3">
                    <span className="text-xs text-content-muted block">{language === 'zh' ? '- 全部总负债' : '- Total Debt'}</span>
                    <span className="text-xs font-semibold text-negative font-mono">
                      -{pricingData.bridge.less_total_debt >= 1e9
                        ? `$${(pricingData.bridge.less_total_debt / 1e9).toFixed(2)}B`
                        : `$${(pricingData.bridge.less_total_debt / 1e6).toFixed(1)}M`}
                    </span>
                  </div>

                  <div className="prism-surface-subtle p-3">
                    <span className="text-xs text-content-muted block">{language === 'zh' ? '- 年度 SBC 扣除' : '- Annual SBC'}</span>
                    <span className="text-xs font-semibold text-warning-text font-mono">
                      -{pricingData.bridge.less_sbc_annual >= 1e9
                        ? `$${(pricingData.bridge.less_sbc_annual / 1e9).toFixed(2)}B`
                        : `$${(pricingData.bridge.less_sbc_annual / 1e6).toFixed(1)}M`}
                    </span>
                  </div>

                  <div className="p-3 rounded border border-brand-border bg-brand-bg">
                    <span className="text-xs text-brand-text font-medium block">{language === 'zh' ? '= 归母股权价值' : '= Equity Value'}</span>
                    <span className="text-xs font-semibold text-brand-text font-mono">
                      {pricingData.bridge.equity_value >= 1e9
                        ? `$${(pricingData.bridge.equity_value / 1e9).toFixed(2)}B`
                        : `$${(pricingData.bridge.equity_value / 1e6).toFixed(1)}M`}
                    </span>
                  </div>

                  <div className="prism-surface-subtle p-3">
                    <span className="text-xs text-content-muted block">{language === 'zh' ? '每股公允价值' : 'Fair Value / Share'}</span>
                    <span className="text-xs font-semibold text-positive font-mono">
                      ${pricingData.bridge.fair_value_per_share} {currency}
                    </span>
                  </div>
                </div>
              )}

              {pricingData.bridge?.currency_conversion_note && (
                <p className="text-xs text-content-muted italic px-1">
                  {pricingData.bridge.currency_conversion_note}
                </p>
              )}

              {/* 5x5 Sensitivity Matrix Table */}
              {pricingData.sensitivity_matrix && pricingData.sensitivity_matrix.length > 0 && (
                <div className="overflow-x-auto rounded border border-border-subtle bg-surface-subtle p-3.5">
                  <div className="flex flex-wrap items-center justify-between gap-2 mb-2.5">
                    <span className="text-xs font-semibold text-content-primary">
                      {language === 'zh'
                        ? '5x5 DCF 估值敏感度矩阵 (横轴: 永续增长率 g | 纵轴: 加权平均资本成本 WACC)'
                        : '5x5 DCF Sensitivity Heatmap (Columns: Terminal Growth g | Rows: WACC)'}
                    </span>
                    <span className="text-xs text-content-muted flex items-center gap-3">
                      <span className="inline-flex items-center gap-1">
                        <span className="w-2 h-2 rounded-full bg-positive"></span> &gt;+10% Upside
                      </span>
                      <span className="inline-flex items-center gap-1">
                        <span className="w-2 h-2 rounded-full bg-brand"></span> &lt;-10% Downside
                      </span>
                      <span className="inline-flex items-center gap-1">
                        <span className="w-2 h-2 rounded-sm border border-brand bg-brand-bg"></span> Base Case
                      </span>
                    </span>
                  </div>

                  <table className="w-full text-xs text-center border-collapse">
                    <thead>
                      <tr className="border-b border-border-strong text-content-muted font-mono">
                        <th className="py-1.5 px-2 font-medium text-left">WACC \ g</th>
                        {pricingData.sensitivity_matrix[0].map((col: any, cIdx: number) => (
                          <th key={cIdx} className="py-1.5 px-2 font-medium">
                            {(col.terminal_growth * 100).toFixed(1)}%
                          </th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {pricingData.sensitivity_matrix.map((row: any[], rIdx: number) => (
                        <tr key={rIdx} className="border-b border-border-subtle hover:bg-surface transition-colors">
                          <td className="py-2 px-2 font-mono font-semibold text-content-primary text-left">
                            {(row[0].wacc * 100).toFixed(1)}%
                          </td>
                          {row.map((cell: any, cIdx: number) => {
                            const isBase = rIdx === 2 && cIdx === 2;
                            const isHighUpside = cell.upside_pct > 10.0;
                            const isDeepDownside = cell.upside_pct < -10.0;
                            return (
                              <td
                                key={cIdx}
                                className={`py-2 px-2 font-mono transition-colors relative ${
                                  isBase ? 'ring-1 ring-brand rounded bg-brand-bg font-semibold' : ''
                                } ${
                                  isHighUpside
                                    ? 'text-positive-text bg-positive-bg/50'
                                    : isDeepDownside
                                    ? 'text-brand-text bg-brand-bg/50'
                                    : 'text-content-secondary'
                                }`}
                              >
                                <div className="text-xs font-semibold">${cell.fair_value}</div>
                                <div className="text-xs opacity-80">
                                  {cell.upside_pct >= 0 ? '+' : ''}{cell.upside_pct.toFixed(1)}%
                                </div>
                                {isBase && (
                                  <span className="text-xs font-semibold text-brand block">
                                    BASE
                                  </span>
                                )}
                              </td>
                            );
                          })}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          )}
        </div>
      )}
    </>
  );
};
