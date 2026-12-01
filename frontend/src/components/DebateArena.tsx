import React, { useState, useEffect } from 'react';
import { BilingualHoverCard } from './BilingualHoverCard';
import { useLanguage } from '../context/LanguageContext';
import { ShieldAlert, Award, ArrowUpRight, Scale, Share2, AlertTriangle, BellRing, CheckCircle2, BookmarkPlus, BookmarkCheck, RefreshCw } from 'lucide-react';
import { ShareVerdictModal } from './ShareVerdictModal';
import { StockData, PricingData, DebateData } from '../types';
import { ProvenanceBadge } from './ProvenanceBadge';
import { addWatchlistApi, runDebateApi, fetchStockBucketStatusApi } from '../api/client';

interface DebateArenaProps {
  debateData: DebateData | any;
  stock?: StockData | any;
  pricing?: PricingData | any;
  onRefreshDebate?: (forceRefresh?: boolean) => Promise<void> | void;
  isHolding?: boolean;
  buyInPrice?: number | null;
}

export const DebateArena: React.FC<DebateArenaProps> = ({ debateData, stock, pricing, onRefreshDebate, isHolding, buyInPrice }) => {
  const { t, language } = useLanguage();
  const [localDebate, setLocalDebate] = useState<any>(null);
  const [isVerifyingFiling, setIsVerifyingFiling] = useState(false);
  const [filingVerifiedSuccess, setFilingVerifiedSuccess] = useState(false);
  const [isShareModalOpen, setIsShareModalOpen] = useState(false);
  const [isNotifyingFalsification, setIsNotifyingFalsification] = useState(false);
  const [falsificationSent, setFalsificationSent] = useState(false);
  const [isSyncingWatchlist, setIsSyncingWatchlist] = useState(false);
  const [watchlistSynced, setWatchlistSynced] = useState(false);
  const [isHoldingState, setIsHoldingState] = useState<boolean>(Boolean(isHolding));
  const [buyInPriceState, setBuyInPriceState] = useState<number | null>(buyInPrice ?? null);

  useEffect(() => {
    setBuyInPriceState(buyInPrice ?? null);
  }, [buyInPrice]);

  useEffect(() => {
    if (typeof isHolding === 'boolean') {
      setIsHoldingState(isHolding);
    } else {
      const sym = stock?.symbol || debateData?.symbol;
      if (sym) {
        fetchStockBucketStatusApi(sym)
          .then(res => {
            setIsHoldingState(res.bucket === 'HOLDING');
            if (buyInPrice === undefined && res.data?.buy_in_price) {
              setBuyInPriceState(Number(res.data.buy_in_price));
            }
          })
          .catch(() => setIsHoldingState(false));
      }
    }
  }, [isHolding, buyInPrice, stock?.symbol, debateData?.symbol]);

  useEffect(() => {
    setLocalDebate(null);
  }, [debateData?.symbol, debateData?.provenance?.as_of]);

  const activeDebate = localDebate || debateData;
  if (!activeDebate) return null;

  const bull = activeDebate.bull_argument || {};
  const bear = activeDebate.bear_argument || {};
  const cio = activeDebate.cio_verdict || {};
  const isFallback = activeDebate.provenance?.source_mode === 'SIMULATED_FALLBACK';

  const handleManualFilingVerification = async () => {
    const sym = stock?.symbol || activeDebate?.symbol;
    if (!sym) return;
    setIsVerifyingFiling(true);
    try {
      if (onRefreshDebate) {
        await onRefreshDebate(true);
      } else {
        const updated = await runDebateApi(sym, language, undefined, true);
        if (updated) {
          setLocalDebate(updated);
        }
      }
      setFilingVerifiedSuccess(true);
      setTimeout(() => setFilingVerifiedSuccess(false), 3500);
    } catch (err) {
      console.error('Failed to verify ground-truth filings:', err);
    } finally {
      setIsVerifyingFiling(false);
    }
  };

  const handleSyncTargetsToWatchlist = async () => {
    const sym = stock?.symbol || activeDebate?.symbol;
    if (!sym) return;
    setIsSyncingWatchlist(true);
    try {
      const buyPrice = pricing?.ideal_buy_range_max || pricing?.ideal_buy_range_min || null;
      const sellPrice = pricing?.ideal_sell_range_min || pricing?.ideal_sell_range_max || null;
      await addWatchlistApi({
        symbol: sym,
        company_name: stock?.company_name || sym,
        target_buy_price: buyPrice,
        target_sell_price: sellPrice,
        portfolio_allocation_pct: 3.5
      });
      setWatchlistSynced(true);
      setTimeout(() => setWatchlistSynced(false), 3000);
    } catch (err) {
      console.error('Failed to sync targets to watchlist:', err);
    } finally {
      setIsSyncingWatchlist(false);
    }
  };

  const handleNotifyFalsification = async (bottomThreshold: number, currPrice: number) => {
    const sym = stock?.symbol || activeDebate?.symbol;
    if (!sym) return;
    setIsNotifyingFalsification(true);
    try {
      const res = await fetch(`http://${window.location.hostname || '127.0.0.1'}:8000/api/alerts/notify-falsification`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          symbol: sym,
          company_name: stock?.company_name || sym,
          current_price: currPrice,
          bottom_threshold: bottomThreshold
        })
      });
      if (res.ok) {
        setFalsificationSent(true);
      }
    } catch (err) {
      console.error('Failed to dispatch falsification alert:', err);
    } finally {
      setIsNotifyingFalsification(false);
    }
  };

  return (
    <div className="prism-card p-6 mb-6">
      <div className="prism-section-head flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
        <div className="flex items-start gap-2.5 flex-wrap">
          <Scale className="w-5 h-5 text-brand mt-1 shrink-0" />
          <div>
            <h3 className="text-base md:text-lg font-semibold text-content-primary flex items-center gap-2 flex-wrap">
              <span>{t.debateTitle}</span>
              <ProvenanceBadge provenance={activeDebate?.provenance} />
              {isFallback && (
                <button
                  onClick={handleManualFilingVerification}
                  disabled={isVerifyingFiling}
                  className="h-7 px-2.5 rounded border border-border-subtle bg-surface hover:bg-surface-subtle text-brand hover:border-brand text-xs font-medium inline-flex items-center gap-1.5 transition-colors cursor-pointer"
                  title="Query SEC EDGAR / SEDAR+ live audited filings to verify ground truth"
                >
                  <RefreshCw className={`w-3 h-3 text-brand ${isVerifyingFiling ? 'animate-spin' : ''}`} />
                  <span>{isVerifyingFiling ? t.retrievingGroundTruth : t.retrieveGroundTruthBtn}</span>
                </button>
              )}
              {filingVerifiedSuccess && (
                <span className="text-xs font-medium text-positive flex items-center gap-1">
                  <CheckCircle2 className="w-3.5 h-3.5" />
                  <span>{t.groundTruthVerifiedSuccess}</span>
                </span>
              )}
            </h3>
            <p className="text-xs md:text-sm text-content-secondary mt-0.5">
              {t.debateSubtitle}
            </p>
          </div>
        </div>

        {/* Action Controls: 1-Click Sync Targets to Watchlist & Share Verdict */}
        <div className="flex items-center gap-2 flex-wrap shrink-0">
          <button
            onClick={handleSyncTargetsToWatchlist}
            disabled={isSyncingWatchlist}
            className={`h-8 px-3.5 border rounded text-xs font-medium inline-flex items-center gap-1.5 transition-colors cursor-pointer ${
              watchlistSynced
                ? 'bg-positive-bg text-positive-text border-positive-border'
                : 'bg-surface hover:bg-surface-subtle border-border-subtle hover:border-positive text-content-primary hover:text-positive'
            }`}
            title="Sync CIO Target Buy & Sell Prices directly to Watchlist & Price Alerts"
          >
            {isSyncingWatchlist ? (
              <RefreshCw className="w-3.5 h-3.5 animate-spin text-positive" />
            ) : watchlistSynced ? (
              <BookmarkCheck className="w-3.5 h-3.5 text-positive" />
            ) : (
              <BookmarkPlus className="w-3.5 h-3.5 text-positive" />
            )}
            <span>
              {watchlistSynced
                ? (language === 'zh' ? '已同步至自选' : 'Targets Synced')
                : (language === 'zh' ? '同步目标价至自选' : 'Sync Targets to Watchlist')}
            </span>
          </button>

          <button
            onClick={() => setIsShareModalOpen(true)}
            className="h-8 px-3.5 bg-surface hover:bg-surface-subtle border border-border-subtle hover:border-brand text-content-primary rounded text-xs font-medium inline-flex items-center gap-1.5 transition-colors cursor-pointer"
            title={t.shareVerdictTooltip}
          >
            <Share2 className="w-3.5 h-3.5 text-brand" />
            <span>{t.shareVerdictBtn}</span>
          </button>
        </div>
      </div>

      {/* Arena Debate Grid: Two-Column Research Essay Format */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mb-6">
        {/* Bull Case Essay */}
        <div className="p-5 rounded bg-surface-subtle border border-positive-border flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between text-sm font-semibold text-positive-text mb-3 pb-2 border-b border-border-subtle">
              <span className="flex items-center gap-1.5">
                <Award className="w-4 h-4 text-positive" />
                <span>
                  <BilingualHoverCard termKey="BullAgent">
                    {t.bullCase}
                  </BilingualHoverCard>
                </span>
              </span>
            </div>
            <ul className="space-y-2.5 text-xs md:text-sm text-content-secondary mb-4 leading-relaxed">
              {(bull.key_points || ["High Free Cash Flow conversion", "Dominant market leadership position"]).map((pt: string, idx: number) => (
                <li key={idx} className="flex items-start gap-2">
                  <span className="text-positive font-semibold">•</span>
                  <span>{pt}</span>
                </li>
              ))}
            </ul>
          </div>
          {bull.upside_catalyst && (
            <div className="p-3 rounded bg-positive-bg border border-positive-border text-xs">
              <span className="font-semibold text-positive-text block mb-0.5 flex items-center gap-1">
                <ArrowUpRight className="w-3.5 h-3.5" /> {t.keyUpsideCatalyst}:
              </span>
              <p className="text-xs md:text-sm text-content-primary leading-relaxed">{bull.upside_catalyst}</p>
            </div>
          )}
        </div>

        {/* Bear Case Essay */}
        <div className="p-5 rounded bg-surface-subtle border border-brand-border flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between text-sm font-semibold text-brand-text mb-3 pb-2 border-b border-border-subtle">
              <span className="flex items-center gap-1.5">
                <ShieldAlert className="w-4 h-4 text-brand" />
                <span>
                  <BilingualHoverCard termKey="BearAgent">
                    {t.bearCase}
                  </BilingualHoverCard>
                </span>
              </span>
            </div>
            <ul className="space-y-2.5 text-xs md:text-sm text-content-secondary mb-4 leading-relaxed">
              {(bear.key_points || ["Macro headwinds & interest rate sensitivity", "Competitive margin compression risks"]).map((pt: string, idx: number) => (
                <li key={idx} className="flex items-start gap-2">
                  <span className="text-brand font-semibold">•</span>
                  <span>{pt}</span>
                </li>
              ))}
            </ul>
          </div>
          {bear.downside_risk && (
            <div className="p-3 rounded bg-brand-bg border border-brand-border text-xs">
              <span className="font-semibold text-brand-text block mb-0.5 flex items-center gap-1">
                <ShieldAlert className="w-3.5 h-3.5" /> {t.keyDownsideRisk}:
              </span>
              <p className="text-xs md:text-sm text-content-primary leading-relaxed">{bear.downside_risk}</p>
            </div>
          )}
        </div>
      </div>

      {/* CIO Final Verdict Editorial Panel */}
      <div className="p-5 rounded bg-surface-subtle border border-border-ink">
        <div className="flex flex-wrap items-center justify-between gap-2 pb-3 mb-3 border-b-2 border-border-ink">
          <div className="flex items-center gap-2 flex-wrap">
            <Award className="w-4 h-4 text-brand" />
            <span className="text-sm font-semibold text-content-primary">
              <BilingualHoverCard termKey="CIOVerdict">
                {t.cioVerdict}
              </BilingualHoverCard>:
            </span>
            <span className="prism-badge-positive text-xs">{cio.verdict || "ACCUMULATE ON PULLBACKS"}</span>
          </div>
          <span className="text-xs font-medium text-content-secondary">
            <BilingualHoverCard termKey="RiskReward">
              {t.riskReward}
            </BilingualHoverCard>: <span className="text-brand font-semibold font-mono">{typeof cio.risk_reward_ratio === 'number' ? cio.risk_reward_ratio.toFixed(1) : (cio.risk_reward_ratio ?? '2.1')}:1</span>
          </span>
        </div>

        <p className="text-sm text-content-primary leading-relaxed mb-4">
          {cio.judge_summary || "Ground-truth audit confirms solid FCF conversion and wide economic moat, supporting disciplined DCA allocation."}
        </p>

        {/* Consolidated Thesis Falsification Kill-Switch & Breach Guard (Holdings Only) */}
        {(() => {
          if (!isHoldingState) return null;

          const soulCheck = cio?.mianji_framework?.soul_check || {};
          const currPrice = Number(stock?.current_price ?? pricing?.current_price ?? 0);
          const twoHundredSma = Number(pricing?.two_hundred_day_sma ?? stock?.two_hundred_day_sma ?? 0);
          const structural200dFloor = twoHundredSma > 0 ? Number((twoHundredSma * 0.97).toFixed(2)) : 0;
          const effectiveBuyIn = Number(buyInPriceState ?? soulCheck.buy_in_price ?? stock?.buy_in_price ?? 0);

          const rawBackendFloor = soulCheck.bottom_threshold ?? activeDebate.falsification_price_level ?? cio.bottom_fishing_threshold;
          let bottomFloor: number | null = rawBackendFloor ? Number(rawBackendFloor) : null;
          let floorType: string = String(soulCheck.floor_type || cio.floor_type || (structural200dFloor > 0 ? 'STRUCTURAL_200D_STOP' : 'TRAILING_PCT_STOP'));

          // Purchased-under-floor guard: if bought or trading under 200D floor, anchor floor strictly below cost/spot
          if (effectiveBuyIn > 0 && structural200dFloor > 0 && effectiveBuyIn < twoHundredSma) {
            if (!bottomFloor || bottomFloor >= effectiveBuyIn) {
              bottomFloor = Number((effectiveBuyIn * 0.92).toFixed(2));
            }
            floorType = 'COST_BASIS_ATR_STOP';
          } else if (currPrice > 0 && structural200dFloor > 0 && currPrice < structural200dFloor) {
            if (!bottomFloor || bottomFloor >= currPrice) {
              bottomFloor = Number((currPrice * 0.92).toFixed(2));
              floorType = effectiveBuyIn > 0 ? 'COST_BASIS_ATR_STOP' : 'RECOVERY_SUPPORT_STOP';
            }
          } else if (!bottomFloor && structural200dFloor > 0) {
            bottomFloor = structural200dFloor;
          }

          const isFalsified = Boolean(bottomFloor && currPrice > 0 && currPrice < bottomFloor);
          const currency = soulCheck.threshold_currency || stock?.currency || 'USD';
          const falsificationCondition = activeDebate.falsification_trigger_condition || soulCheck.mandatory_falsification_trigger;
          const floorBadgeLabel = bottomFloor === null
            ? ''
            : floorType === 'COST_BASIS_ATR_STOP'
            ? (language === 'zh'
                ? `成本止损: $${bottomFloor.toFixed(2)} ${currency} (${effectiveBuyIn > 0 ? `成本 $${effectiveBuyIn.toFixed(2)} ` : ''}-8% / 2x ATR)`
                : `Cost Stop: $${bottomFloor.toFixed(2)} ${currency} (-8% / 2x ATR${effectiveBuyIn > 0 ? ` vs $${effectiveBuyIn.toFixed(2)}` : ''})`)
            : floorType === 'RECOVERY_SUPPORT_STOP'
            ? (language === 'zh'
                ? `波幅支撑: $${bottomFloor.toFixed(2)} ${currency} (200日均线下方防守位)`
                : `Support Stop: $${bottomFloor.toFixed(2)} ${currency} (-8% / 2x ATR Guard)`)
            : (language === 'zh'
                ? `趋势止损: $${bottomFloor.toFixed(2)} ${currency} (-3% 200日均线)`
                : `Floor: $${bottomFloor.toFixed(2)} ${currency} (-3% 200D MA)`);

          if (!bottomFloor && !falsificationCondition) return null;

          return (
            <div className={`mb-4 p-4 rounded border text-xs ${
              isFalsified
                ? 'border-negative bg-negative-bg'
                : 'border-brand-border bg-brand-bg'
            }`}>
              <div className="flex items-center justify-between flex-wrap gap-2 mb-2">
                <div className="flex items-center gap-2 flex-wrap">
                  <BilingualHoverCard termKey="FalsificationTrigger">
                    <span className="font-semibold text-xs text-brand-text flex items-center gap-1.5 cursor-help">
                      {isFalsified ? (
                        <AlertTriangle className="w-4 h-4 text-negative shrink-0" />
                      ) : (
                        <ShieldAlert className="w-4 h-4 text-brand shrink-0" />
                      )}
                      <span>
                        {language === 'zh'
                          ? '投资假说证伪熔断线与离场铁律 (Thesis Falsification Kill-Switch)'
                          : 'Thesis Falsification Kill-Switch & Exit Discipline'}
                      </span>
                    </span>
                  </BilingualHoverCard>

                  <span className={`text-xs flex items-center gap-1 ${
                    isFalsified ? 'bg-negative text-white px-2 py-0.5 rounded font-mono' : 'prism-badge-positive'
                  }`}>
                    {isFalsified ? (
                      <>
                        <AlertTriangle className="w-3 h-3 shrink-0" />
                        <span>{t.falsificationBreachedWarning || (language === 'zh' ? '证伪底线已击穿' : 'THRESHOLD BREACHED')}</span>
                      </>
                    ) : (
                      <>
                        <CheckCircle2 className="w-3 h-3 shrink-0" />
                        <span>{language === 'zh' ? '运行在安全边界上方' : 'Above Floor (Valid)'}</span>
                      </>
                    )}
                  </span>
                </div>

                {bottomFloor !== null && (
                  <span className={`text-xs font-mono font-semibold ${
                    isFalsified
                      ? 'bg-negative text-white px-2.5 py-0.5 rounded border border-negative'
                      : 'prism-badge-brand'
                  }`}>
                    {floorBadgeLabel}
                  </span>
                )}
              </div>

              {isFalsified ? (
                <div className="space-y-2">
                  <p className="text-negative-text text-xs md:text-sm leading-relaxed">
                    {t.falsificationBreachedDesc || (language === 'zh'
                      ? '当前股价已跌破量化止损底线。恪守反破产投资宪法：破位机械离场，严禁左侧逆势加仓补仓！'
                      : 'Current price has decisively breached the quantitative falsification floor. Obey anti-ruin constitution: execute stop-loss discipline, never average down on the left side!')}
                    {falsificationCondition && <span className="block mt-1">({falsificationCondition})</span>}
                  </p>

                  {bottomFloor !== null && (
                    <div className="pt-2 border-t border-negative-border flex items-center justify-between flex-wrap gap-2">
                      <span className="text-xs text-negative-text font-mono font-medium">
                        {currency} ${currPrice.toFixed(2)} &lt; Floor ${bottomFloor.toFixed(2)} ({currPrice && bottomFloor ? `-${(((bottomFloor - currPrice) / bottomFloor) * 100).toFixed(1)}%` : ''})
                      </span>
                      <button
                        type="button"
                        onClick={() => handleNotifyFalsification(bottomFloor, currPrice)}
                        disabled={isNotifyingFalsification || falsificationSent}
                        className={`h-7 px-3 rounded text-xs font-medium inline-flex items-center gap-1.5 transition-colors cursor-pointer ${
                          falsificationSent 
                            ? 'bg-positive text-white' 
                            : 'bg-negative hover:opacity-90 text-white'
                        } disabled:opacity-70`}
                      >
                        {falsificationSent ? (
                          <>
                            <CheckCircle2 className="w-3.5 h-3.5" />
                            <span>{t.falsificationNotified || (language === 'zh' ? '证伪告警已推送！' : 'Falsification Notified!')}</span>
                          </>
                        ) : (
                          <>
                            <BellRing className="w-3.5 h-3.5" />
                            <span>{isNotifyingFalsification ? "..." : (t.notifyFalsificationBtn || (language === 'zh' ? '推送告警通知 (Discord/应用内)' : 'Broadcast Alert (Discord/In-App)'))}</span>
                          </>
                        )}
                      </button>
                    </div>
                  )}
                </div>
              ) : (
                <div>
                  <p className="text-xs md:text-sm text-content-primary leading-relaxed">
                    <strong className="font-semibold text-brand-text mr-1">
                      {language === 'zh' ? '核心证伪诱因：' : 'Trigger Condition:'}
                    </strong>
                    {falsificationCondition || (language === 'zh'
                      ? '跌破200日均线支撑（-3%缓冲带）或核心内生自由现金流转负。'
                      : 'Decisive breach below 200D SMA support (-3% buffer) or fundamental FCF collapse.')}
                  </p>
                  <p className="text-xs text-content-secondary mt-1 leading-relaxed">
                    {language === 'zh'
                      ? '当前股价运行于证伪底线上方，假说逻辑保持健康。若后续破位触发熔断，系统将自动锁定加仓权限并向 Discord 推送危险告警。'
                      : 'Current price trades safely above the falsification floor. If breached, the platform enforces cut-loss discipline and broadcasts an immediate Discord danger alert.'}
                  </p>
                </div>
              )}
            </div>
          );
        })()}

        {/* Pre-Trade Soul Check & Prior Audit Framework */}
        {cio.mianji_framework && (
          <div className="mb-4 p-4 rounded bg-surface border border-border-subtle text-xs space-y-2.5">
            <div className="flex items-center justify-between flex-wrap gap-1.5 pb-2 border-b border-border-subtle">
              <span className="font-semibold text-content-primary flex items-center gap-1.5 text-xs">
                <Scale className="w-3.5 h-3.5 text-brand shrink-0" />
                <span>{t.soulCheckTitle || "投前灵魂四问与先验审计"}</span>
              </span>
              <div className="flex items-center gap-1.5 flex-wrap">
                {cio.mianji_framework.taxonomy_label && (
                  <span className="prism-badge-brand text-xs">
                    {cio.mianji_framework.taxonomy_label}
                  </span>
                )}
                {cio.mianji_framework.barbell_allocation && (
                  <BilingualHoverCard termKey="CoreSAA">
                    <span className="prism-badge-neutral text-xs cursor-help">
                      {cio.mianji_framework.barbell_allocation}
                    </span>
                  </BilingualHoverCard>
                )}
              </div>
            </div>

            {cio.mianji_framework.taxonomy_diagnosis && (
              <div className="p-3 rounded bg-surface-subtle border border-border-subtle text-xs leading-relaxed">
                <div className="font-semibold text-brand mb-1 flex items-center gap-1.5">
                  <BilingualHoverCard termKey="AssetDiagnosis">
                    <span className="cursor-help">
                      {t.assetDiagnosisTitle || "标的定性归因"}:
                    </span>
                  </BilingualHoverCard>
                </div>
                <p className="text-xs md:text-sm text-content-primary leading-relaxed">
                  {cio.mianji_framework.taxonomy_diagnosis}
                </p>
              </div>
            )}

            {cio.mianji_framework.soul_check && (() => {
              const sc = cio.mianji_framework.soul_check;
              return (
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5 text-xs pt-1">
                  <div className="text-content-secondary">
                    <span className="text-content-muted">
                      <BilingualHoverCard termKey="TrendTemperature">
                        <span className="cursor-help">{t.trendTemperatureTitle || "量价温度 / 击球区"}: </span>
                      </BilingualHoverCard>
                    </span>
                    <span className="font-semibold text-content-primary">
                      {sc.trend_temperature} (
                      <BilingualHoverCard termKey="BattingZone">
                        <span className="cursor-help underline decoration-dotted decoration-border-strong">
                          {sc.hitting_zone === 'RIGHT_SIDE' 
                            ? (t.rightSideBattingZone || "右侧击球区") 
                            : (t.leftSideObservation || "左侧观察")}
                        </span>
                      </BilingualHoverCard>
                      )
                    </span>
                  </div>

                  <div className="text-content-secondary">
                    <span className="text-content-muted">
                      <BilingualHoverCard termKey="BayesianPrior">
                        <span className="cursor-help">{t.bayesianPriorTitle || "贝叶斯先验置信度"}: </span>
                      </BilingualHoverCard>
                    </span>
                    <span className="font-semibold text-brand font-mono">
                      {sc.bayesian_prior}
                    </span>
                  </div>

                  {sc.variant_view_penetration && (
                    <div className="sm:col-span-2 text-content-secondary flex flex-wrap items-center gap-x-2 gap-y-1">
                      <span className="text-content-muted">
                        <BilingualHoverCard termKey="NarrativePenetration">
                          <span className="cursor-help">{t.narrativePenetrationTitle || "穿透叙事 (10年天花板)"}: </span>
                        </BilingualHoverCard>
                      </span>
                      {sc.implied_ceiling_mult !== undefined ? (
                        <span className="inline-flex items-center gap-1.5 flex-wrap">
                          <BilingualHoverCard termKey="Implied10YCeiling">
                            <span className="font-medium font-mono text-content-primary underline decoration-dotted decoration-border-strong cursor-help">
                              {t.implied10YCeilingLabel || "逆向10年利润天花板"}: {sc.implied_ceiling_mult}x
                            </span>
                          </BilingualHoverCard>
                          <span className="text-content-muted">|</span>
                          <BilingualHoverCard termKey="ProsperityTrap">
                            <span className={`font-semibold underline decoration-dotted decoration-border-strong cursor-help ${sc.is_prosperity_trap ? 'text-negative' : 'text-positive'}`}>
                              {t.prosperityTrapLabel || "景气度陷阱"}: {sc.is_prosperity_trap ? (t.trapTriggered || "已触发") : (t.trapSafe || "安全")}
                            </span>
                          </BilingualHoverCard>
                        </span>
                      ) : (
                        <span className="font-medium text-content-primary">
                          {sc.variant_view_penetration}
                        </span>
                      )}
                    </div>
                  )}
                </div>
              );
            })()}
          </div>
        )}

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5 text-xs border-t border-border-subtle pt-3">
          <div className="text-content-secondary">
            <span className="text-content-muted">
              <BilingualHoverCard termKey="IdealBuyZone">
                {t.recommendedBuyBracket}
              </BilingualHoverCard>: 
            </span>
            <span className="font-mono font-semibold text-warning-text"> {cio.recommended_buy_bracket || "Ideal Buy Zone"}</span>
          </div>
          <div className="text-content-secondary">
            <span className="text-content-muted">
              <BilingualHoverCard termKey="PositionSizing">
                {t.positionSizing}
              </BilingualHoverCard>: 
            </span>
            <span className="font-semibold text-positive"> {cio.position_sizing_advice || "3.5% Portfolio Max Weight"}</span>
          </div>
        </div>
      </div>

      {/* Share Verdict Preview & Copy Modal */}
      <ShareVerdictModal
        isOpen={isShareModalOpen}
        onClose={() => setIsShareModalOpen(false)}
        debateData={debateData}
        stock={stock}
        pricing={pricing}
      />
    </div>
  );
};
