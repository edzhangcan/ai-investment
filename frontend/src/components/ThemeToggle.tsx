import React from 'react';
import { Sun, Moon } from 'lucide-react';
import { useTheme } from '../context/ThemeContext';
import { useLanguage } from '../context/LanguageContext';

interface ThemeToggleProps {
  className?: string;
  showLabel?: boolean;
}

export const ThemeToggle: React.FC<ThemeToggleProps> = ({ className = '', showLabel = true }) => {
  const { theme, toggleTheme } = useTheme();
  const { t } = useLanguage();
  const isDark = theme === 'dark';

  return (
    <button
      onClick={toggleTheme}
      type="button"
      aria-label={isDark ? 'Switch to Light Mode' : 'Switch to Dark Mode'}
      title={isDark ? 'Switch to Light Mode' : 'Switch to Dark Mode'}
      className={`h-8 relative inline-flex items-center justify-center gap-2 px-3 rounded border text-xs font-medium transition-colors cursor-pointer shrink-0 bg-surface border-border-subtle hover:border-border-strong text-content-primary ${className}`}
    >
      <div className="relative w-3.5 h-3.5 flex items-center justify-center shrink-0">
        {isDark ? (
          <Sun className="w-3.5 h-3.5 text-brand" />
        ) : (
          <Moon className="w-3.5 h-3.5 text-content-secondary" />
        )}
      </div>
      {showLabel && (
        <span className="hidden sm:inline">
          {isDark ? t.themeDark : t.themeLight}
        </span>
      )}
    </button>
  );
};
