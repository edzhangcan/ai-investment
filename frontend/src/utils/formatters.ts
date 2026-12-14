/**
 * Prism Loop Shared Formatter Utilities
 * Centralized pure helpers for sentiment objects and action/batting-zone status badges.
 */

import { SentimentData } from '../types';

/**
 * Safely extracts human-readable tone from sentiment string or SentimentData object.
 * Prevents React object-as-child runtime crashes.
 */
export const getSentimentTone = (
  sentiment: SentimentData | string | null | undefined,
  fallback: string = 'Neutral'
): string => {
  if (!sentiment) return fallback;
  if (typeof sentiment === 'string') return sentiment;
  if (typeof sentiment === 'object') {
    return (
      sentiment.tone ||
      (typeof sentiment.score === 'number' ? `Score ${sentiment.score}` : fallback)
    );
  }
  return String(sentiment);
};

/**
 * Formats action status and batting-zone tag strings for UI badges.
 *
 * Invariant: English output MUST NOT contain dashes (`-`) or underscores (`_`);
 * all separator characters are normalized to spaces and trimmed.
 */
export const formatStatusTag = (status?: string, lang: string = 'en'): string => {
  if (!status) return '';
  if (lang === 'zh') {
    if (status === 'IN_BUY_ZONE') return '买入区间';
    if (status === 'LEFT_SIDE_WATCH') return '左侧观察';
    if (status === 'PULLBACK_WATCH') return '回调观察';
    if (status === 'GROWTH_PREMIUM') return '成长溢价';
    if (status === 'OVEREXTENDED') return '估值偏高';
    if (status === 'RIGHT_SIDE') return '右侧击球区';
    if (status === 'LEFT_SIDE') return '左侧观察';
    if (status === 'TREND_CONTINUATION') return '趋势延续';
    if (status === 'SUPPORT_BOUNCE') return '均线支撑反弹';
    if (status === 'BOTTOM_REVERSAL') return '底部反转突破';
  }
  return status.replace(/[-_]/g, ' ').trim();
};
