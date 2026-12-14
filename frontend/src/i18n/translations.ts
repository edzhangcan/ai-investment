import { LanguageMode, Translations } from './types';
import { EN_TRANSLATIONS } from './en';

export type { LanguageMode, Translations } from './types';
export { EN_TRANSLATIONS } from './en';

const LOCALE_CACHE: Partial<Record<LanguageMode, Translations>> = {
  en: EN_TRANSLATIONS,
};

export async function loadTranslations(mode: LanguageMode): Promise<Translations> {
  if (LOCALE_CACHE[mode]) {
    return LOCALE_CACHE[mode] as Translations;
  }
  if (mode === 'zh') {
    const mod = await import('./zh');
    LOCALE_CACHE.zh = mod.ZH_TRANSLATIONS;
    return mod.ZH_TRANSLATIONS;
  }
  if (mode === 'hybrid') {
    const mod = await import('./hybrid');
    LOCALE_CACHE.hybrid = mod.HYBRID_TRANSLATIONS;
    return mod.HYBRID_TRANSLATIONS;
  }
  return EN_TRANSLATIONS;
}

export function getCachedTranslations(mode: LanguageMode): Translations {
  return LOCALE_CACHE[mode] || EN_TRANSLATIONS;
}
