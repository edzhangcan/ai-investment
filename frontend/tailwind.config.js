/**
 * Prism Loop Design System v2.0 — "Paper & Vermilion" (纸墨朱砂)
 * Strict <= 3-color palette: Warm Paper/Obsidian Ink (90%) + Terracotta Vermilion (6%) + Muted Celadon (4%).
 * Legacy Tailwind rainbow hues (violet, indigo, sky, emerald, rose, amber, slate) are harmonized directly
 * onto these 3 muted families so zero purple-blue or multi-color neon can appear anywhere in Light or Dark mode.
 */

const WARM_INK_NEUTRAL = {
  50: '#FAF8F4',
  100: '#F4F2EC',
  200: '#E5E0D5',
  300: '#D4CEC1',
  400: '#9E9689',
  500: '#7A7267',
  600: '#5C554C',
  700: '#3D3832',
  800: '#2C2A26',
  900: '#1F1E1C',
  950: '#161514',
};

const VERMILION_SCALE = {
  50: '#FAF1ED',
  100: '#F6E8E2',
  200: '#E8CABC',
  300: '#DFB3A2',
  400: '#E07F5A',
  500: '#C95A35',
  600: '#B84A27',
  700: '#96381B',
  800: '#6E2914',
  900: '#4A1D10',
  950: '#2B1F1A',
};

const CELADON_SCALE = {
  50: '#F1F6F3',
  100: '#E5EFEA',
  200: '#C4DBD0',
  300: '#9EC2B1',
  400: '#79AD96',
  500: '#528770',
  600: '#3D6B58',
  700: '#2E5444',
  800: '#223E32',
  900: '#192E25',
  950: '#1B2722',
};

const UMBER_OCHRE_SCALE = {
  50: '#FAF4EC',
  100: '#F5ECE0',
  200: '#E5D1B5',
  300: '#D6B78D',
  400: '#CFA065',
  500: '#B57736',
  600: '#9A5B25',
  700: '#7D4719',
  800: '#5E3513',
  900: '#42250E',
  950: '#2A2219',
};

/** @type {import('tailwindcss').Config} */
export default {
  darkMode: 'class',
  content: [
    './index.html',
    './src/**/*.{js,ts,jsx,tsx}',
  ],
  theme: {
    extend: {
      colors: {
        canvas: 'var(--bg-canvas)',
        surface: {
          DEFAULT: 'var(--bg-surface)',
          subtle: 'var(--bg-surface-subtle)',
          hover: 'var(--bg-surface-hover)',
        },
        border: {
          subtle: 'var(--border-subtle)',
          strong: 'var(--border-strong)',
          ink: 'var(--border-ink)',
        },
        content: {
          primary: 'var(--text-primary)',
          secondary: 'var(--text-secondary)',
          muted: 'var(--text-muted)',
        },
        brand: {
          DEFAULT: 'var(--accent-brand)',
          hover: 'var(--accent-brand-hover)',
          bg: 'var(--accent-brand-bg)',
          border: 'var(--accent-brand-border)',
          text: 'var(--accent-brand-text)',
        },
        positive: {
          DEFAULT: 'var(--accent-positive)',
          hover: 'var(--accent-positive-hover)',
          bg: 'var(--accent-positive-bg)',
          border: 'var(--accent-positive-border)',
          text: 'var(--accent-positive-text)',
        },
        negative: {
          DEFAULT: 'var(--accent-negative)',
          bg: 'var(--accent-negative-bg)',
          border: 'var(--accent-negative-border)',
          text: 'var(--accent-negative-text)',
        },
        warning: {
          DEFAULT: 'var(--accent-warning)',
          bg: 'var(--accent-warning-bg)',
          border: 'var(--accent-warning-border)',
          text: 'var(--accent-warning-text)',
        },
        // Global 3-Color Palette Harmonization (eliminates all purple-blue & rainbow hues across legacy classes)
        slate: WARM_INK_NEUTRAL,
        gray: WARM_INK_NEUTRAL,
        zinc: WARM_INK_NEUTRAL,
        violet: VERMILION_SCALE,
        purple: VERMILION_SCALE,
        indigo: WARM_INK_NEUTRAL,
        rose: VERMILION_SCALE,
        red: VERMILION_SCALE,
        emerald: CELADON_SCALE,
        green: CELADON_SCALE,
        teal: CELADON_SCALE,
        sky: CELADON_SCALE,
        blue: CELADON_SCALE,
        cyan: CELADON_SCALE,
        amber: UMBER_OCHRE_SCALE,
        orange: UMBER_OCHRE_SCALE,
        yellow: UMBER_OCHRE_SCALE,
      },
      fontFamily: {
        editorial: [
          'Noto Serif SC',
          'Source Han Serif SC',
          'Songti SC',
          'STSong',
          'Georgia',
          'Times New Roman',
          'serif',
        ],
        serif: [
          'Noto Serif SC',
          'Source Han Serif SC',
          'Songti SC',
          'STSong',
          'Georgia',
          'serif',
        ],
        sans: [
          'Archivo',
          'Inter',
          '-apple-system',
          'BlinkMacSystemFont',
          'Segoe UI',
          'Noto Sans SC',
          'PingFang SC',
          'sans-serif',
        ],
        mono: [
          'IBM Plex Mono',
          'JetBrains Mono',
          'ui-monospace',
          'SFMono-Regular',
          'Menlo',
          'Consolas',
          'monospace',
        ],
      },
      borderRadius: {
        sm: '2px',
        DEFAULT: '4px',
        md: '4px',
        lg: '4px',
        xl: '4px',
        '2xl': '6px',
        '3xl': '8px',
      },
      boxShadow: {
        'prism-sm': '0 1px 2px 0 rgba(36, 33, 29, 0.04)',
        'prism-card': '0 1px 2px 0 rgba(36, 33, 29, 0.04)',
      },
    },
  },
  plugins: [],
};
