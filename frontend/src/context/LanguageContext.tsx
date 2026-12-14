import React, { createContext, useContext, useState, useEffect } from 'react';
import {
  LanguageMode,
  Translations,
  getCachedTranslations,
  loadTranslations,
} from '../i18n/translations';

interface LanguageContextType {
  language: LanguageMode;
  setLanguage: (mode: LanguageMode) => void;
  t: Translations;
}

const LanguageContext = createContext<LanguageContextType | undefined>(undefined);

const LOCAL_STORAGE_KEY = 'ai_investment_lang_mode';

export const LanguageProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [language, setLanguageState] = useState<LanguageMode>(() => {
    const saved = localStorage.getItem(LOCAL_STORAGE_KEY) as LanguageMode;
    if (saved && ['en', 'zh', 'hybrid'].includes(saved)) {
      return saved;
    }
    return 'en';
  });
  const [t, setT] = useState<Translations>(() => getCachedTranslations(language));

  useEffect(() => {
    let active = true;
    const isCjk = language === 'zh' || language === 'hybrid';
    document.documentElement.dataset.lang = language;
    document.documentElement.lang = isCjk ? 'zh-CN' : 'en';

    if (isCjk && !document.getElementById('prism-cjk-fonts')) {
      const link = document.createElement('link');
      link.id = 'prism-cjk-fonts';
      link.rel = 'stylesheet';
      link.href = 'https://fonts.googleapis.com/css2?family=Noto+Sans+SC:wght@400;500&family=Noto+Serif+SC:wght@400;500;600;700&display=swap';
      document.head.appendChild(link);
    }

    loadTranslations(language)
      .then((loaded) => {
        if (active) setT(loaded);
      })
      .catch(() => {});

    return () => {
      active = false;
    };
  }, [language]);

  const setLanguage = (mode: LanguageMode) => {
    setLanguageState(mode);
    localStorage.setItem(LOCAL_STORAGE_KEY, mode);
  };

  return (
    <LanguageContext.Provider value={{ language, setLanguage, t }}>
      {children}
    </LanguageContext.Provider>
  );
};

export const useLanguage = (): LanguageContextType => {
  const context = useContext(LanguageContext);
  if (!context) {
    throw new Error('useLanguage must be used within a LanguageProvider');
  }
  return context;
};
