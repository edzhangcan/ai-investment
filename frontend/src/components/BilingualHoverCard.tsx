import React, { useState, useEffect, useRef, useLayoutEffect } from 'react';
import { createPortal } from 'react-dom';
import { getCachedJargonDictionary, loadJargonDictionary } from '../utils/jargonLoader';
import { HelpCircle, Sparkles, X, TrendingUp } from 'lucide-react';
import { useLanguage } from '../context/LanguageContext';

interface BilingualHoverCardProps {
  termKey?: string;
  customEn?: {
    term: string;
    definition: string;
    analogy?: string;
    favor_explanation?: string;
  };
  customZh?: {
    term: string;
    definition: string;
    analogy?: string;
    favor_explanation?: string;
  };
  children?: React.ReactNode;
  isPlainTalk?: boolean;
}

export const BilingualHoverCard: React.FC<BilingualHoverCardProps> = ({
  termKey,
  customEn,
  customZh,
  children,
  isPlainTalk: _isPlainTalk = false
}) => {
  const { language, t } = useLanguage();
  const [isOpen, setIsOpen] = useState(false);
  const [isHovered, setIsHovered] = useState(false);
  const [jargonDict, setJargonDict] = useState<Record<string, any> | null>(() => getCachedJargonDictionary());
  const triggerRef = useRef<HTMLSpanElement>(null);
  const popoverRef = useRef<HTMLDivElement>(null);

  const [positionStyle, setPositionStyle] = useState<{
    left: number;
    top?: number;
    bottom?: number;
    width: number;
  }>({ left: 0, top: 0, width: 384 });

  const showPopover = isHovered || isOpen;

  useEffect(() => {
    if (!termKey || jargonDict) return;
    if (!showPopover && children) return;
    let mounted = true;
    loadJargonDictionary()
      .then((dict) => {
        if (mounted) setJargonDict(dict);
      })
      .catch(() => {});
    return () => {
      mounted = false;
    };
  }, [termKey, showPopover, children, jargonDict]);

  const dictData = termKey && jargonDict ? jargonDict[termKey] : null;

  const termEn = customEn?.term || dictData?.term_en || "Financial Metric";
  const termZh = customZh?.term || dictData?.term_zh || "金融术语指标";
  const defEn = customEn?.definition || dictData?.definition_en || "Institutional metric definition.";
  const defZh = customZh?.definition || dictData?.definition_zh || "机构级别指标定义与说明。";
  const analogyEn = customEn?.analogy || dictData?.analogy_en;
  const analogyZh = customZh?.analogy || dictData?.analogy_zh;
  const favorEn = customEn?.favor_explanation || dictData?.favor_explanation_en;
  const favorZh = customZh?.favor_explanation || dictData?.favor_explanation_zh;

  useLayoutEffect(() => {
    if (showPopover && triggerRef.current) {
      const rect = triggerRef.current.getBoundingClientRect();
      const cardWidth = Math.min(384, window.innerWidth - 32);
      
      let leftPos = rect.left + rect.width / 2 - cardWidth / 2;
      leftPos = Math.max(16, Math.min(window.innerWidth - cardWidth - 16, leftPos));

      const spaceAbove = rect.top;

      if (spaceAbove >= 260) {
        const bottomOffset = window.innerHeight - rect.top + 8;
        setPositionStyle({
          left: leftPos,
          bottom: bottomOffset,
          width: cardWidth,
        });
      } else {
        const topOffset = rect.bottom + 8;
        setPositionStyle({
          left: leftPos,
          top: topOffset,
          width: cardWidth,
        });
      }
    }
  }, [showPopover, isHovered, isOpen, language]);

  const displayTitle = children || (language === 'zh' ? termZh : language === 'hybrid' ? `${termZh} (${termEn})` : termEn);

  const popoverContent = (
    <div
      ref={popoverRef}
      style={{
        position: 'fixed',
        left: `${positionStyle.left}px`,
        ...(positionStyle.bottom !== undefined ? { bottom: `${positionStyle.bottom}px` } : {}),
        ...(positionStyle.top !== undefined ? { top: `${positionStyle.top}px` } : {}),
        width: `${positionStyle.width}px`,
        zIndex: 9999999,
        backgroundColor: 'var(--bg-surface)',
        opacity: 1,
      }}
      className="p-4 prism-modal-content border-2 border-brand text-left pointer-events-auto transition-opacity duration-150 animate-fade-in"
      onMouseEnter={() => setIsHovered(true)}
      onMouseLeave={() => setIsHovered(false)}
    >
      {/* Header Bar with Title and Close X Button */}
      <div className="flex items-center justify-between border-b border-border-ink pb-2 mb-3">
        <div className="flex items-center gap-2 text-brand font-semibold text-xs">
          <Sparkles className="w-4 h-4 text-brand shrink-0" />
          <span className="truncate">{language === 'zh' ? termZh : termEn}</span>
        </div>
        <button
          type="button"
          aria-label="Close"
          onClick={(e) => {
            e.stopPropagation();
            setIsOpen(false);
            setIsHovered(false);
          }}
          className="p-1 text-content-muted hover:text-content-primary hover:bg-surface-subtle rounded-[4px] transition-colors cursor-pointer shrink-0 ml-2"
        >
          <X className="w-4 h-4" />
        </button>
      </div>

      {/* Subtitle Chinese (rendered in zh and hybrid modes) */}
      {language !== 'en' && (
        <div className="text-xs font-semibold text-content-primary mb-2.5 flex items-center gap-1.5">
          <span className="prism-badge-neutral">中</span>
          <span>{termZh}</span>
        </div>
      )}

      {/* English Definition (rendered in en and hybrid modes) */}
      {language !== 'zh' && (
        <div className="mb-2.5">
          <div className="text-xs font-semibold tracking-wider uppercase text-warning mb-0.5">English Definition:</div>
          <p className="text-xs text-content-primary font-normal leading-relaxed prism-surface-subtle p-2.5">
            {defEn}
          </p>
        </div>
      )}

      {/* Chinese Definition (rendered in zh and hybrid modes) */}
      {language !== 'en' && (
        <div className="mb-2.5">
          <div className="text-xs font-semibold tracking-wider uppercase text-warning mb-0.5">中文解析：</div>
          <p className="text-xs text-content-primary font-normal leading-relaxed prism-surface-subtle p-2.5">
            {defZh}
          </p>
        </div>
      )}

      {/* Favorable Direction & Interpretation Section */}
      {((language !== 'zh' && favorEn) || (language !== 'en' && favorZh)) && (
        <div className="mb-2.5 p-2.5 rounded-[6px] border border-positive-border bg-positive-bg text-xs text-content-primary leading-relaxed">
          <div className="font-semibold text-positive text-xs mb-1 flex items-center gap-1.5 uppercase tracking-wider">
            <TrendingUp className="w-3.5 h-3.5 text-positive shrink-0" />
            <span>{language === 'zh' ? '优劣势研判与方向解读' : language === 'hybrid' ? 'Favorable Direction (研判方向)' : 'Favorable Direction & Impact'}</span>
          </div>
          {language !== 'zh' && favorEn && (
            <p className="text-xs font-normal text-content-secondary mb-1">
              {favorEn}
            </p>
          )}
          {language !== 'en' && favorZh && (
            <p className="text-xs font-normal text-content-secondary">
              {favorZh}
            </p>
          )}
        </div>
      )}

      {/* Everyday Analogy Box */}
      {((language !== 'zh' && analogyEn) || (language !== 'en' && analogyZh)) && (
        <div className="p-3 prism-surface-subtle border-warning text-xs text-content-primary leading-relaxed">
          <div className="font-semibold text-warning text-xs mb-1 flex items-center gap-1">
            <span>{t.everydayAnalogyHeader}</span>
          </div>
          {language !== 'zh' && analogyEn && (
            <p className="mb-1 text-xs font-normal text-content-secondary">{analogyEn}</p>
          )}
          {language !== 'en' && analogyZh && (
            <p className="text-xs font-normal text-content-secondary">{analogyZh}</p>
          )}
        </div>
      )}
    </div>
  );

  return (
    <span
      ref={triggerRef}
      className="relative inline-block cursor-pointer"
      onMouseEnter={() => setIsHovered(true)}
      onMouseLeave={() => setIsHovered(false)}
      onClick={(e) => {
        e.stopPropagation();
        setIsOpen((prev) => !prev);
      }}
    >
      <span className="group inline-flex items-center gap-1 hover:text-brand border-b border-dashed border-border-strong hover:border-brand transition-colors">
        <span>{displayTitle}</span>
        <HelpCircle className="w-3.5 h-3.5 inline shrink-0 text-brand/70 group-hover:text-brand transition-colors" />
      </span>

      {/* Render popover via React Portal directly into document.body */}
      {showPopover && createPortal(popoverContent, document.body)}
    </span>
  );
};
