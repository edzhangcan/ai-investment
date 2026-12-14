import React, { useEffect, useState } from 'react';
import { BookOpen, X } from 'lucide-react';
import { getCachedJargonDictionary, loadJargonDictionary } from '../utils/jargonLoader';

interface GlossaryModalProps {
  isOpen: boolean;
  onClose: () => void;
  titleEn: string;
  titleZh: string;
  subtitleEn?: string;
  subtitleZh?: string;
  termKeys: string[];
  isZh: boolean;
}

interface JargonEntry {
  term_en?: string;
  term_zh?: string;
  definition_en?: string;
  definition_zh?: string;
  analogy_en?: string;
  analogy_zh?: string;
}

/**
 * Reusable Paper & Vermilion glossary modal rendering bilingual definitions and analogies
 * from frontend/data/jargon_dictionary.json without duplicated inline prose.
 */
export const GlossaryModal: React.FC<GlossaryModalProps> = ({
  isOpen,
  onClose,
  titleEn,
  titleZh,
  subtitleEn,
  subtitleZh,
  termKeys,
  isZh,
}) => {
  const [dict, setDict] = useState<Record<string, JargonEntry>>(() => getCachedJargonDictionary() || {});

  useEffect(() => {
    if (!isOpen) return;
    let mounted = true;
    loadJargonDictionary()
      .then((loaded) => {
        if (mounted) setDict(loaded as Record<string, JargonEntry>);
      })
      .catch(() => {});
    return () => {
      mounted = false;
    };
  }, [isOpen]);

  if (!isOpen) return null;
  const entries = termKeys
    .map((k) => ({ key: k, data: dict[k] }))
    .filter((item) => Boolean(item.data));

  return (
    <div
      className="fixed inset-0 z-50 bg-black/50 flex items-center justify-center p-4"
      role="dialog"
      aria-modal="true"
      aria-label={isZh ? titleZh : titleEn}
      onClick={onClose}
    >
      <div
        className="w-full max-w-3xl max-h-[85vh] bg-surface border border-border-ink rounded-[6px] shadow-xl flex flex-col overflow-hidden"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="px-5 py-4 bg-surface-subtle border-b border-border-subtle flex items-start justify-between gap-3">
          <div className="flex items-start gap-2.5">
            <BookOpen className="w-4 h-4 text-brand mt-1 shrink-0" />
            <div>
              <h3 className="text-base font-semibold text-content-primary font-editorial">
                {isZh ? titleZh : titleEn}
              </h3>
              {(subtitleEn || subtitleZh) && (
                <p className="text-xs text-content-muted mt-0.5 font-editorial">
                  {isZh ? subtitleZh || subtitleEn : subtitleEn || subtitleZh}
                </p>
              )}
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="p-1.5 rounded-[4px] border border-border-subtle hover:border-brand text-content-secondary hover:text-content-primary cursor-pointer"
            aria-label={isZh ? '关闭术语弹窗' : 'Close glossary modal'}
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <div className="p-5 overflow-y-auto space-y-3 text-xs">
          {entries.map(({ key, data }) => (
            <div
              key={key}
              className="p-3.5 rounded-[4px] bg-surface-subtle border border-border-subtle space-y-1.5"
            >
              <div className="font-semibold text-content-primary font-editorial">
                {isZh ? data.term_zh || data.term_en : data.term_en || data.term_zh}
              </div>
              <p className="text-content-secondary leading-relaxed">
                {isZh ? data.definition_zh || data.definition_en : data.definition_en || data.definition_zh}
              </p>
              {(data.analogy_en || data.analogy_zh) && (
                <p className="text-content-muted font-editorial leading-relaxed pt-1 border-t border-border-subtle/60">
                  <strong className="text-content-primary font-medium">
                    {isZh ? '直观理解: ' : 'Why It Matters: '}
                  </strong>
                  {isZh ? data.analogy_zh || data.analogy_en : data.analogy_en || data.analogy_zh}
                </p>
              )}
            </div>
          ))}
        </div>

        <div className="px-5 py-3 bg-surface-subtle border-t border-border-subtle flex justify-end">
          <button
            type="button"
            onClick={onClose}
            className="px-4 py-1.5 rounded-[4px] bg-brand hover:bg-brand-hover text-white text-xs font-medium cursor-pointer"
          >
            {isZh ? '知道了' : 'Close'}
          </button>
        </div>
      </div>
    </div>
  );
};
