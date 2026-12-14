import React, { useState } from 'react';
import { PrismSvgChart, PrismSvgReferenceLine, PrismSvgSeries } from './charts/PrismSvgChart';
import { PricingChartHeader } from './equity/PricingChartHeader';
import { useLanguage } from '../context/LanguageContext';
import { AlertTriangle } from 'lucide-react';
import { ReverseDcfPanel } from './equity/ReverseDcfPanel';
import { ValuationBridgeMatrix } from './equity/ValuationBridgeMatrix';

interface PricingChartProps {
  pricingData: any;
  stockData?: any;
}

export const PricingChart: React.FC<PricingChartProps> = ({ pricingData, stockData }) => {
  const { language } = useLanguage();
  const [timeframe, setTimeframe] = useState<'1M' | '3M' | '6M' | '1Y' | '5Y'>('1Y');
  const [show50D, setShow50D] = useState(true);
  const [show200D, setShow200D] = useState(true);
  const [showDCF, setShowDCF] = useState(true);
  const [isLog, setIsLog] = useState(false);

  if (!pricingData) return null;

  const currentPrice = pricingData.current_price;
  const fiftySma = pricingData.fifty_day_sma;
  const twoHundredSma = pricingData.two_hundred_day_sma;
  const dcfFairValue = pricingData.dcf_fair_value;
  const buyMin = pricingData.ideal_buy_range_min;
  const buyMax = pricingData.ideal_buy_range_max;
  const currency = pricingData.currency || "USD";
  const taxonomy = pricingData.taxonomy;
  const reverseDcf = pricingData.reverse_dcf;
  const shareholderYield = pricingData.total_shareholder_yield_pct ?? taxonomy?.total_shareholder_yield_pct ?? 0.0;
  const dcfApplicable = pricingData.dcf_applicable !== false;

  // Volume Telemetry
  const volume = pricingData.volume ?? stockData?.volume;
  const avgVolume = pricingData.average_volume ?? stockData?.average_volume;
  const volumePace = (volume && avgVolume && avgVolume > 0) ? volume / avgVolume : null;

  // Authentic historical series from Yahoo Finance or fallback
  const rawSeries = pricingData.historical_series || stockData?.historical_series || [];

  // Points count depending on timeframe
  const pointsMap: Record<string, number> = {
    '1M': 21,
    '3M': 63,
    '6M': 126,
    '1Y': 252,
    '5Y': 500
  };
  const targetPoints = pointsMap[timeframe] || 63;

  let chartData: Array<{
    date: string;
    displayDate: string;
    Price: number;
    "50D_SMA": number | null;
    "200D_SMA": number | null;
    volume?: number | null;
  }> = [];

  if (rawSeries && rawSeries.length >= 2) {
    const closesArr = rawSeries.map((pt: any, idx: number) =>
      idx === rawSeries.length - 1 && currentPrice > 0 ? currentPrice : Number(pt.close || 0)
    );
    const rollingSma = (idx: number, win: number): number | null => {
      if (idx + 1 < win) return null;
      let sum = 0;
      for (let j = idx - win + 1; j <= idx; j++) sum += closesArr[j];
      return Math.round((sum / win) * 100) / 100;
    };

    const fullSeries = rawSeries.map((pt: any, idx: number) => {
      let displayDate = pt.date;
      try {
        const parts = pt.date.split('-');
        if (parts.length === 3) {
          const dtObj = new Date(Date.UTC(parseInt(parts[0]), parseInt(parts[1]) - 1, parseInt(parts[2])));
          displayDate = dtObj.toLocaleDateString(language === 'zh' ? 'zh-CN' : 'en-US', {
            month: 'short',
            day: 'numeric',
            timeZone: 'UTC'
          });
        }
      } catch {
        displayDate = pt.date;
      }
      return {
        date: pt.date,
        displayDate,
        Price: closesArr[idx],
        "50D_SMA": rollingSma(idx, 50),
        "200D_SMA": rollingSma(idx, 200),
        volume: pt.volume
      };
    });
    chartData = fullSeries.slice(-targetPoints);
  }

  return (
    <div className="prism-card p-6 mb-6">
      <PricingChartHeader
        pricingData={pricingData}
        reverseDcf={reverseDcf}
        taxonomy={taxonomy}
        dcfApplicable={dcfApplicable}
        buyMin={buyMin}
        buyMax={buyMax}
        dcfFairValue={dcfFairValue}
        currentPrice={currentPrice}
        fiftySma={fiftySma}
        twoHundredSma={twoHundredSma}
        currency={currency}
        volume={volume}
        avgVolume={avgVolume}
        volumePace={volumePace}
        shareholderYield={shareholderYield}
        timeframe={timeframe}
        setTimeframe={setTimeframe}
        show50D={show50D}
        setShow50D={setShow50D}
        show200D={show200D}
        setShow200D={setShow200D}
        showDCF={showDCF}
        setShowDCF={setShowDCF}
        isLog={isLog}
        setIsLog={setIsLog}
      />

      {/* Chart Canvas */}
      {chartData.length < 2 ? (
        <div className="h-64 w-full rounded border border-dashed border-border-subtle bg-surface-subtle flex flex-col items-center justify-center p-6 text-center text-xs text-content-muted space-y-1.5">
          <AlertTriangle className="w-5 h-5 text-warning" />
          <span className="font-semibold text-content-primary">
            {language === 'zh' ? '暂无足够实盘日线历史序列 (未伪造走势图)' : 'Real Daily Price History Unavailable (No Synthetic Chart Rendered)'}
          </span>
          <span>
            {language === 'zh' ? `当前现价 $${currentPrice} ${currency} · 50D SMA $${fiftySma} · 200D SMA $${twoHundredSma}` : `Current Quote $${currentPrice} ${currency} · 50D SMA $${fiftySma} · 200D SMA $${twoHundredSma}`}
          </span>
        </div>
      ) : (
      <div className="h-64 w-full">
        <PrismSvgChart
          data={chartData}
          xKey="displayDate"
          height={256}
          isLog={isLog}
          formatY={(v) => `$${v.toLocaleString(undefined, { maximumFractionDigits: 2 })}`}
          formatXLabel={(d) =>
            d?.date ? `${language === 'zh' ? '交易日' : 'Trading Date'}: ${d.date}` : String(d?.displayDate ?? '')
          }
          series={[
            {
              key: 'Price',
              label: language === 'zh' ? '收盘价' : 'Close Price',
              color: 'var(--accent-positive)',
              strokeWidth: 2.2,
              fillArea: true,
              fillOpacity: 0.22,
              formatValue: (v) => `$${v} ${currency}`,
            },
            ...(show50D
              ? [
                  {
                    key: '50D_SMA',
                    label: '50D SMA',
                    color: 'var(--accent-brand)',
                    strokeWidth: 1.5,
                    dashArray: '4 4',
                    formatValue: (v: number) => `$${v} ${currency}`,
                  } as PrismSvgSeries,
                ]
              : []),
            ...(show200D
              ? [
                  {
                    key: '200D_SMA',
                    label: '200D SMA',
                    color: 'var(--text-muted)',
                    strokeWidth: 1.75,
                    dashArray: '2 2',
                    formatValue: (v: number) => `$${v} ${currency}`,
                  } as PrismSvgSeries,
                ]
              : []),
          ]}
          shadedBand={
            dcfApplicable && buyMin && buyMax
              ? { yMin: buyMin, yMax: buyMax, color: 'var(--accent-positive)', opacity: 0.08 }
              : undefined
          }
          referenceLines={[
            ...(dcfApplicable && buyMax
              ? [{ y: buyMax, label: `Buy Ceiling ($${buyMax})`, color: 'var(--accent-positive)', dashArray: '3 3' } as PrismSvgReferenceLine]
              : []),
            ...(dcfApplicable && buyMin
              ? [{ y: buyMin, label: `Buy Floor ($${buyMin})`, color: 'var(--accent-positive-text)', dashArray: '3 3' } as PrismSvgReferenceLine]
              : []),
            ...(dcfApplicable && showDCF && dcfFairValue
              ? [{ y: dcfFairValue, label: `DCF ($${dcfFairValue})`, color: 'var(--accent-warning)', strokeWidth: 2, dashArray: '', labelPosition: 'right' } as PrismSvgReferenceLine]
              : []),
          ]}
          ariaLabel="Historical daily price chart with moving averages and buy zone"
        />
      </div>
      )}

      <ReverseDcfPanel reverseDcf={reverseDcf} />

      <ValuationBridgeMatrix pricingData={pricingData} currency={currency} />
    </div>
  );
};

