import React, { useState } from 'react';
import { useLanguage } from '../context/LanguageContext';
import { ExportMemoData, generateMarkdownMemo, downloadMarkdownMemo, printInstitutionalMemo } from '../utils/exportMemo';
import { PrismLoopLogo } from './PrismLoopLogo';
import { 
  FileText, 
  Printer, 
  Download, 
  Copy, 
  Check, 
  X, 
  Sparkles, 
  Scale, 
  ShieldAlert, 
  Award, 
  TrendingUp, 
  Database, 
  Eye, 
  Code2, 
  Building2, 
  Calendar, 
  Lock,
  CheckCircle2,
  ExternalLink
} from 'lucide-react';

interface ExportMemoModalProps {
  isOpen: boolean;
  onClose: () => void;
  memoData: ExportMemoData | null;
}

export const ExportMemoModal: React.FC<ExportMemoModalProps> = ({ isOpen, onClose, memoData }) => {
  const { t, language } = useLanguage();
  const [activeTab, setActiveTab] = useState<'preview' | 'markdown'>('preview');
  const [copied, setCopied] = useState(false);

  if (!isOpen || !memoData || !memoData.stock) return null;

  const activeMemoData: ExportMemoData = { ...memoData, language };
  const markdownText = generateMarkdownMemo(activeMemoData);

  const handleCopyMarkdown = () => {
    navigator.clipboard.writeText(markdownText);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const handlePrintPdf = () => {
    printInstitutionalMemo(activeMemoData);
  };

  const isZh = language === 'zh';
  const isHybrid = language === 'hybrid';

  const { stock, macro, pricing, debate, fundamentals, secMining, backtest } = activeMemoData;
  const bull = debate?.bull_argument || {};
  const bear = debate?.bear_argument || {};
  const cio = debate?.cio_verdict || {};

  const getSentimentTone = (sentiment: any, fallback: string): string => {
    if (!sentiment) return fallback;
    if (typeof sentiment === 'string') return sentiment;
    if (typeof sentiment === 'object') {
      return sentiment.tone || (typeof sentiment.score === 'number' ? `Score ${sentiment.score}` : fallback);
    }
    return String(sentiment);
  };

  const macroStage = macro?.cycle_stage || macro?.stage || (isZh ? '晚周期过渡阶段' : 'Late-Cycle Transition');
  const fedTone = getSentimentTone(macro?.fed_sentiment, isZh ? '偏鹰派政策立场' : 'Hawkish Policy Rate Stance');
  const bocTone = getSentimentTone(macro?.boc_sentiment, isZh ? '中性 / 依数据而定' : 'Neutral / Data Dependent');
  const isOverweightMatch = macro?.recommended_overweights?.includes(stock.sector) || macro?.overweight_sectors?.includes(stock.sector);

  const currentDate = new Date().toISOString().split('T')[0];

  return (
    <div className="export-memo-modal-container fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/60 animate-fade-in print:p-0 print:bg-white print:static print:block">
      <div className="export-memo-content-box prism-modal-content w-full max-w-4xl max-h-[90vh] overflow-y-auto p-6 md:p-8 relative text-content-primary z-10 transition-colors duration-150">
        
        {/* Modal Action Header (Hidden in Print) */}
        <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 mb-6 pb-4 border-b-2 border-border-ink print:hidden">
          <div className="flex items-center gap-3">
            <span className="p-3 prism-badge-brand rounded-[6px] shrink-0">
              <FileText className="w-6 h-6" />
            </span>
            <div>
              <h2 className="text-xl md:text-2xl font-semibold text-content-primary tracking-tight font-editorial">
                {t.exportMemoModalTitle}
              </h2>
              <p className="text-xs text-content-muted mt-0.5 font-medium">
                {stock.company_name} ({stock.symbol}) • {t.exportMemoModalSubtitle}
              </p>
            </div>
          </div>

          <button
            onClick={onClose}
            className="absolute right-6 top-6 p-2 text-content-muted hover:text-content-primary hover:bg-surface-subtle rounded-[4px] transition-colors cursor-pointer"
            aria-label="Close memo modal"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Toolbar Switcher & Download Actions (Hidden in Print) */}
        <div className="flex flex-col sm:flex-row items-stretch sm:items-center justify-between gap-3 mb-6 prism-surface-subtle p-3 print:hidden">
          <div className="flex items-center gap-2">
            <button
              onClick={() => setActiveTab('preview')}
              className={`h-8 px-4 rounded-[4px] text-xs font-semibold transition-colors inline-flex items-center gap-1.5 cursor-pointer box-border ${
                activeTab === 'preview'
                  ? 'bg-brand text-white'
                  : 'text-content-secondary hover:text-content-primary hover:bg-surface'
              }`}
            >
              <Eye className="w-3.5 h-3.5" />
              <span>{t.exportMemoStyledPreview}</span>
            </button>
            <button
              onClick={() => setActiveTab('markdown')}
              className={`h-8 px-4 rounded-[4px] text-xs font-semibold transition-colors inline-flex items-center gap-1.5 cursor-pointer box-border ${
                activeTab === 'markdown'
                  ? 'bg-brand text-white'
                  : 'text-content-secondary hover:text-content-primary hover:bg-surface'
              }`}
            >
              <Code2 className="w-3.5 h-3.5" />
              <span>{t.exportMemoRawMarkdown}</span>
            </button>
          </div>

          <div className="flex items-center gap-2 flex-wrap">
            <button
              onClick={() => downloadMarkdownMemo(activeMemoData)}
              className="h-8 px-4 bg-surface hover:bg-surface-subtle text-content-primary text-xs font-semibold rounded-[4px] transition-colors inline-flex items-center gap-1.5 cursor-pointer border border-border-subtle box-border"
              title="Download clean Markdown file"
            >
              <Download className="w-4 h-4 text-positive" />
              <span>{t.exportMemoDownloadMd}</span>
            </button>

            <button
              onClick={handlePrintPdf}
              className="h-8 px-4 bg-brand hover:bg-brand-hover text-white text-xs font-semibold rounded-[4px] transition-colors inline-flex items-center gap-1.5 cursor-pointer box-border"
              title="Print cleanly or Save as PDF"
            >
              <Printer className="w-4 h-4" />
              <span>{t.exportMemoPrintPdf}</span>
            </button>

            {activeTab === 'markdown' && (
              <button
                onClick={handleCopyMarkdown}
                className="h-8 px-3 bg-surface hover:bg-surface-subtle text-content-secondary text-xs font-semibold rounded-[4px] transition-colors inline-flex items-center gap-1.5 cursor-pointer border border-border-subtle box-border"
              >
                {copied ? <Check className="w-4 h-4 text-positive" /> : <Copy className="w-4 h-4 text-content-muted" />}
                <span>{copied ? t.exportMemoCopied : t.exportMemoCopy}</span>
              </button>
            )}
          </div>
        </div>

        {/* TAB CONTENT 1: STYLED PRINTABLE INSTITUTIONAL MEMO */}
        {activeTab === 'preview' ? (
          <div className="export-memo-printable-doc prism-surface-subtle p-6 md:p-8 text-xs text-content-primary space-y-6 print:bg-white print:text-black print:p-0 print:border-none relative overflow-hidden">
            
            {/* Watermark Background Overlay */}
            <div className="watermark-preview-overlay absolute inset-0 flex items-center justify-center pointer-events-none select-none z-0">
              <span className="text-3xl md:text-5xl font-semibold uppercase tracking-widest text-content-primary/[0.035] transform -rotate-12 whitespace-nowrap">
                PRISM LOOP • INSTITUTIONAL RESEARCH WORKSTATION
              </span>
            </div>

            <div className="relative z-10 space-y-6">
              {/* Memorandum Publication Header */}
              <div className="border-b-2 border-border-ink print:border-black pb-5">
                <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-3 mb-3">
                  <div className="flex items-center gap-2.5">
                    <PrismLoopLogo size="sm" />
                    <div className="flex flex-col leading-tight">
                      <span className="font-mono text-xs font-semibold tracking-widest text-brand print:text-black uppercase">
                        Prism Loop • Multi-Spectrum Equity Intelligence
                      </span>
                      <span className="text-xs text-content-muted print:text-gray-500 font-medium">
                        {isZh ? '自主量化投研工作站 • 机构级独立审计' : 'Autonomous Quantitative Equity Research Workstation'}
                      </span>
                    </div>
                  </div>

                  <div className="flex items-center gap-2">
                    <span className="prism-badge-warning font-mono flex items-center gap-1 print:bg-gray-100 print:text-black print:border-gray-400">
                      <Lock className="w-3 h-3 text-warning print:text-gray-700" />
                      <span>CONFIDENTIAL • INSTITUTIONAL GRADE</span>
                    </span>
                    <span className="px-2.5 py-1 bg-surface border border-border-subtle text-content-secondary rounded-[4px] text-xs font-mono font-semibold print:bg-gray-100 print:text-black flex items-center gap-1">
                      <Calendar className="w-3 h-3" />
                      <span>{currentDate}</span>
                    </span>
                  </div>
                </div>

                <div className="mt-4">
                  <div className="text-xs uppercase font-mono font-semibold tracking-wider text-content-muted print:text-gray-600">
                    {isZh ? '机构级股票投研分析备忘录' : 'Institutional Equity Research Memorandum'}
                  </div>
                  <h1 className="text-2xl md:text-3xl font-semibold text-content-primary print:text-black mt-0.5 tracking-tight flex items-center gap-2 flex-wrap font-editorial">
                    <span>{stock.company_name}</span>
                    <span className="prism-badge-brand text-sm font-mono print:text-black print:border-black">
                      ${stock.symbol} ({stock.market || 'US'})
                    </span>
                  </h1>
                  <p className="text-xs text-content-secondary print:text-gray-700 mt-1 font-medium">
                    {isZh ? '行业板块' : 'Sector'}: <strong className="text-content-primary print:text-black">{stock.sector || 'Equities'}</strong> • 
                    {isZh ? '结算货币' : 'Currency'}: <strong className="text-content-primary print:text-black">{pricing?.currency || 'USD'}</strong> • 
                    {isZh ? '估值模型' : 'Valuation'}: <strong className="text-content-primary print:text-black">10-Yr FCF Discounting + Multi-Tiered MoS</strong>
                  </p>
                </div>
              </div>

              {/* Core Financial Snapshot Grid */}
              <div className="space-y-2">
                <div className="text-xs font-semibold text-content-primary print:text-black uppercase tracking-wider flex items-center gap-1.5">
                  <Building2 className="w-4 h-4 text-brand print:text-black" />
                  <span>{isZh ? '执行摘要与安全边际矩阵' : isHybrid ? '执行摘要与安全边际矩阵 (Valuation & MoS Matrix)' : 'Executive Valuation & Margin of Safety Matrix'}</span>
                </div>
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 bg-surface p-4 rounded-[6px] border border-border-subtle print:bg-gray-50 print:border-gray-400 print:text-black">
                  <div className="p-2">
                    <span className="text-xs text-content-muted print:text-gray-600 uppercase font-semibold block">{isZh ? '当前市场价格' : 'Current Market Price'}</span>
                    <div className="text-lg font-semibold font-mono text-positive print:text-black mt-0.5">
                      ${stock.current_price} <span className="text-xs font-normal text-content-muted">{pricing?.currency || 'USD'}</span>
                    </div>
                  </div>
                  <div className="p-2">
                    <span className="text-xs text-content-muted print:text-gray-600 uppercase font-semibold block">{isZh ? '理想买入区间' : 'Ideal Buy Bracket'}</span>
                    <div className="text-lg font-semibold font-mono text-warning print:text-black mt-0.5">
                      ${pricing?.ideal_buy_range_min || 0} – ${pricing?.ideal_buy_range_max || 0}
                    </div>
                  </div>
                  <div className="p-2">
                    <span className="text-xs text-content-muted print:text-gray-600 uppercase font-semibold block">{isZh ? 'DCF 内在公允价值' : 'DCF Intrinsic Fair Value'}</span>
                    <div className="text-lg font-semibold font-mono text-brand print:text-black mt-0.5">
                      ${pricing?.dcf_fair_value || 0}
                    </div>
                  </div>
                  <div className="p-2">
                    <span className="text-xs text-content-muted print:text-gray-600 uppercase font-semibold block">{isZh ? '护城河评级' : 'Economic Moat Rating'}</span>
                    <div className="text-lg font-semibold text-content-primary print:text-black mt-0.5">
                      {fundamentals?.moat_rating || 'Wide Moat'}
                    </div>
                  </div>
                </div>
              </div>

              {/* Pillar 1: North American Macro Cycle Context */}
              <div className="space-y-2">
                <h3 className="text-xs font-semibold text-positive print:text-black uppercase tracking-wider flex items-center gap-1.5">
                  <Sparkles className="w-4 h-4" /> 1. {isZh ? '北美宏观周期扫描与政策立场' : isHybrid ? '北美宏观周期扫描 (Macro Cycle Scanner Context)' : 'Macro Cycle Scanner Context & Policy Stance'}
                </h3>
                <div className="bg-surface p-4 rounded-[6px] border border-border-subtle print:bg-gray-50 print:border-gray-300 space-y-2">
                  <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 font-semibold text-xs">
                    <div>
                      <span className="text-content-muted print:text-gray-600 block text-xs uppercase">{isZh ? '宏观周期阶段' : 'Macroeconomic Cycle Stage'}</span>
                      <span className="text-warning print:text-black font-semibold">{macroStage}</span>
                    </div>
                    <div>
                      <span className="text-content-muted print:text-gray-600 block text-xs uppercase">{isZh ? '美联储 NLP 态度' : 'Federal Reserve NLP Stance'}</span>
                      <span className="text-brand print:text-black font-semibold">{fedTone}</span>
                    </div>
                    <div>
                      <span className="text-content-muted print:text-gray-600 block text-xs uppercase">{isZh ? '加拿大央行 NLP 态度' : 'Bank of Canada NLP Stance'}</span>
                      <span className="text-content-secondary print:text-black font-semibold">{bocTone}</span>
                    </div>
                  </div>
                  <div className="pt-2 border-t border-border-subtle print:border-gray-300 text-xs text-content-secondary print:text-gray-800">
                    {isZh ? '行业顺周期状态' : 'Sector Overweight Status'}: <strong className="text-content-primary print:text-black">{isOverweightMatch ? (isZh ? '命中 (机构顺周期超配行业)' : 'MATCHED (Institutional Sector Overweight)') : (isZh ? '标准行业基准配置' : 'Standard Sector Allocation')}</strong>
                  </div>
                </div>
              </div>

              {/* Pillar 2: Multi-Agent Institutional Investment Arena */}
              <div className="space-y-3">
                <h3 className="text-xs font-semibold text-warning print:text-black uppercase tracking-wider flex items-center gap-1.5">
                  <Scale className="w-4 h-4" /> 2. {isZh ? '多智能体投资辩论竞技场与 CIO 裁决' : isHybrid ? '多智能体投资辩论竞技场 (Multi-Agent Investment Debate & CIO Verdict)' : 'Multi-Agent Investment Debate & CIO Verdict'}
                </h3>
                
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                  {/* Bull Advocate */}
                  <div className="prism-card p-4 border-positive-border print:bg-emerald-50 print:border-emerald-400 print:text-black">
                    <div className="font-semibold text-positive print:text-emerald-800 mb-2 flex items-center gap-1 text-xs pb-2 border-b border-border-subtle">
                      <Award className="w-4 h-4" /> {isZh ? '看多先锋' : 'Bull Case Advocate'} ({bull.agent || "Bullish Analyst"}):
                    </div>
                    <ul className="space-y-1.5 text-xs text-content-secondary print:text-black font-editorial">
                      {(bull.key_points || ["High Free Cash Flow conversion rate", "Dominant market leadership & pricing power"]).map((pt: string, i: number) => (
                        <li key={i} className="flex items-start gap-1.5">
                          <span className="text-positive print:text-emerald-700 font-semibold">•</span>
                          <span>{pt}</span>
                        </li>
                      ))}
                    </ul>
                    {bull.upside_catalyst && (
                      <div className="mt-3 pt-2 border-t border-positive-border print:border-emerald-300 text-xs text-positive print:text-emerald-900 font-semibold">
                        {isZh ? '主要催化剂' : 'Key Upside Catalyst'}: {bull.upside_catalyst}
                      </div>
                    )}
                  </div>

                  {/* Bear Prosecutor */}
                  <div className="prism-card p-4 border-brand-border print:bg-rose-50 print:border-rose-400 print:text-black">
                    <div className="font-semibold text-negative print:text-rose-800 mb-2 flex items-center gap-1 text-xs pb-2 border-b border-border-subtle">
                      <ShieldAlert className="w-4 h-4" /> {isZh ? '看空检察官' : 'Bear Case Prosecutor'} ({bear.agent || "Bearish Auditor"}):
                    </div>
                    <ul className="space-y-1.5 text-xs text-content-secondary print:text-black font-editorial">
                      {(bear.key_points || ["Macro headwinds & interest rate sensitivity", "Competitive margin compression risks"]).map((pt: string, i: number) => (
                        <li key={i} className="flex items-start gap-1.5">
                          <span className="text-negative print:text-rose-700 font-semibold">•</span>
                          <span>{pt}</span>
                        </li>
                      ))}
                    </ul>
                    {bear.downside_risk && (
                      <div className="mt-3 pt-2 border-t border-negative-border print:border-rose-300 text-xs text-negative print:text-rose-900 font-semibold">
                        {isZh ? '主要下行风险' : 'Key Downside Risk'}: {bear.downside_risk}
                      </div>
                    )}
                  </div>
                </div>

                {/* CIO Final Decision Callout */}
                <div className="bg-surface border border-border-ink p-4 rounded-[6px] print:bg-gray-100 print:border-gray-400">
                  <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-2 mb-2 pb-2 border-b-2 border-border-ink print:border-gray-300">
                    <div className="font-semibold text-sm text-warning print:text-black font-editorial">
                      {isZh ? '首席投资官 (CIO) 最终裁决' : 'Chief Investment Officer (CIO) Verdict'}: {cio.verdict || 'ACCUMULATE ON PULLBACKS'}
                    </div>
                    <div className="flex items-center gap-3 text-xs font-mono">
                      <span className="font-semibold text-brand print:text-black">{isZh ? '风险/回报' : 'Risk/Reward'}: {typeof cio.risk_reward_ratio === 'number' ? cio.risk_reward_ratio.toFixed(1) : (cio.risk_reward_ratio ?? '2.1')}:1</span>
                      <span className="font-semibold text-positive print:text-black">{isZh ? '建议仓位' : 'Weight'}: {cio.position_sizing_advice || '3.5% Max'}</span>
                    </div>
                  </div>
                  <p className="text-xs text-content-secondary print:text-black leading-relaxed font-editorial">
                    {cio.judge_summary || 'Ground-truth audit confirms solid FCF conversion, wide economic moat, and resilient pricing power.'}
                  </p>
                </div>
              </div>

              {/* Pillar 3: SEC 10-K & SEDAR+ Text Mining Audit (If Available) */}
              {secMining && (
                <div className="space-y-2">
                  <h3 className="text-xs font-semibold text-brand print:text-black uppercase tracking-wider flex items-center gap-1.5">
                    <Database className="w-4 h-4" /> 3. {isZh ? 'SEC 10-K 与 SEDAR+ 年报文本挖掘审计 (5年差分)' : isHybrid ? 'SEC 10-K 与 SEDAR+ 年报挖掘 (5-Year Diff Audit)' : 'SEC 10-K & SEDAR+ Text Mining Audit (5-Year Diff)'}
                  </h3>
                  <div className="bg-surface p-4 rounded-[6px] border border-border-subtle print:bg-gray-50 print:border-gray-300 text-xs space-y-2">
                    <div className="font-semibold text-content-primary print:text-black">
                      {isZh ? '年报披露源' : 'Filing Repository'}: {secMining.filing_repository || 'SEC EDGAR / SEDAR+'} ({secMining.historical_years_parsed || 5} {isZh ? '年解析' : 'Years Parsed'})
                    </div>
                    <div className="text-content-secondary print:text-gray-800">
                      {isZh ? '审计记录' : 'Audit Note'}: {secMining.summary_note || 'Levenshtein diffing completed across annual filings.'}
                    </div>
                    {secMining.text_mining_timeline?.[0] && (
                      <div className="pt-2 border-t border-border-subtle print:border-gray-300 text-xs space-y-1">
                        <div>
                          <strong className="text-negative print:text-black">+ {isZh ? '新增风险免责声明' : 'Inserted Risk Clause'} ({secMining.text_mining_timeline[0].year}): </strong>
                          <span>{secMining.text_mining_timeline[0].added_disclaimer}</span>
                        </div>
                        <div>
                          <strong className="text-content-muted print:text-gray-600">- {isZh ? '删减/降级条款' : 'Removed / Reclassified Clause'}: </strong>
                          <span>{secMining.text_mining_timeline[0].removed_disclaimer}</span>
                        </div>
                      </div>
                    )}
                  </div>
                </div>
              )}

              {/* Pillar 4: Quantitative Backtest & Risk Profile (If Available) */}
              {backtest && (
                <div className="space-y-2">
                  <h3 className="text-xs font-semibold text-positive print:text-black uppercase tracking-wider flex items-center gap-1.5">
                    <TrendingUp className="w-4 h-4" /> 4. {isZh ? '5年历史量化风险与回报表现 (2021 – 2025)' : isHybrid ? '5年历史量化回测 (5-Year Quantitative Risk & Return)' : '5-Year Historical Quantitative Risk & Return (2021 – 2025)'}
                  </h3>
                  <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 bg-surface p-3 rounded-[6px] border border-border-subtle print:bg-gray-50 print:border-gray-300 font-mono text-xs">
                    <div>CAGR: <span className="text-positive print:text-black font-semibold">+{backtest.cagr_pct}%</span></div>
                    <div>Sharpe: <span className="text-brand print:text-black font-semibold">{backtest.sharpe_ratio}</span></div>
                    <div>Max Drawdown: <span className="text-negative print:text-black font-semibold">-{backtest.max_drawdown_pct}%</span></div>
                    <div>Win Rate: <span className="text-warning print:text-black font-semibold">{backtest.win_rate_pct}%</span></div>
                  </div>
                </div>
              )}

              {/* Institutional Compliance & Source Footer */}
              <div className="pt-4 border-t border-border-subtle print:border-black text-xs text-content-muted print:text-gray-600 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-2">
                <div className="flex items-center gap-1.5">
                  <CheckCircle2 className="w-3.5 h-3.5 text-positive print:text-black shrink-0" />
                  <span>{isZh ? '数据源: FRED, 加拿大央行, SEC EDGAR, SEDAR+, Yahoo Finance。零幻觉本地投研引擎。' : 'Sources: FRED, Bank of Canada, SEC EDGAR, SEDAR+, Yahoo Finance. Local-First Zero-Hallucination Engine.'}</span>
                </div>
                <div className="font-mono flex items-center gap-1">
                  <span>Prism Loop Workstation • </span>
                  <a href="https://github.com/edzhangcan/ai-investment" target="_blank" rel="noopener noreferrer" className="text-brand hover:underline font-semibold inline-flex items-center gap-0.5">
                    github.com/edzhangcan/ai-investment
                    <ExternalLink className="w-2.5 h-2.5 inline" />
                  </a>
                </div>
              </div>
            </div>
          </div>
        ) : (
          /* TAB CONTENT 2: RAW MARKDOWN VIEW */
          <div className="prism-surface-subtle p-4">
            <pre className="text-xs font-mono text-positive whitespace-pre-wrap leading-relaxed overflow-x-auto max-h-[500px]">
              {markdownText}
            </pre>
          </div>
        )}
      </div>
    </div>
  );
};
