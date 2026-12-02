import React from 'react';

interface PrismLoopLogoProps {
  size?: 'xs' | 'sm' | 'md' | 'lg' | 'xl';
  variant?: 'color' | 'monotone-white' | 'monotone-dark';
  className?: string;
}

/**
 * Prism Loop v2.0 ("Paper & Vermilion" / 纸墨朱砂) Architectural Seal-Facet Mark.
 * Flat geometric facets in Terracotta Vermilion, Archival Parchment, Celadon Sage, and Sumi Ink.
 */
export const PrismLoopLogo: React.FC<PrismLoopLogoProps> = ({
  size = 'md',
  variant = 'color',
  className = '',
}) => {
  const sizeMap = {
    xs: 'w-5 h-5',
    sm: 'w-6 h-6',
    md: 'w-7 h-7',
    lg: 'w-8 h-8',
    xl: 'w-12 h-12',
  };

  const currentSize = sizeMap[size] || sizeMap.md;

  if (variant === 'monotone-white') {
    return (
      <svg
        viewBox="0 0 100 100"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
        className={`${currentSize} ${className} shrink-0`}
        aria-label="Prism Loop Logo"
      >
        <polygon points="50,8 14,29 32,40 50,50" fill="#EFEEE8" fillOpacity="0.95" />
        <polygon points="14,29 14,71 32,55 32,40" fill="#EFEEE8" fillOpacity="0.75" />
        <polygon points="14,71 50,92 32,55" fill="#EFEEE8" fillOpacity="0.55" />
        <polygon points="50,8 86,29 68,40 50,50" fill="#EFEEE8" fillOpacity="0.85" />
        <polygon points="86,29 86,71 68,55 68,40" fill="#EFEEE8" fillOpacity="0.65" />
        <polygon points="86,71 50,92 68,55" fill="#EFEEE8" fillOpacity="0.45" />
        <polygon points="50,50 32,40 32,55 50,92 68,55 68,40" fill="#EFEEE8" fillOpacity="0.3" />
        <polygon points="50,8 86,29 86,71 50,92 14,71 14,29" stroke="#EFEEE8" strokeWidth="1.2" fill="none" />
      </svg>
    );
  }

  if (variant === 'monotone-dark') {
    return (
      <svg
        viewBox="0 0 100 100"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
        className={`${currentSize} ${className} shrink-0`}
        aria-label="Prism Loop Logo"
      >
        <polygon points="50,8 14,29 32,40 50,50" fill="#24211D" fillOpacity="0.95" />
        <polygon points="14,29 14,71 32,55 32,40" fill="#24211D" fillOpacity="0.75" />
        <polygon points="14,71 50,92 32,55" fill="#24211D" fillOpacity="0.55" />
        <polygon points="50,8 86,29 68,40 50,50" fill="#24211D" fillOpacity="0.85" />
        <polygon points="86,29 86,71 68,55 68,40" fill="#24211D" fillOpacity="0.65" />
        <polygon points="86,71 50,92 68,55" fill="#24211D" fillOpacity="0.45" />
        <polygon points="50,50 32,40 32,55 50,92 68,55 68,40" fill="#24211D" fillOpacity="0.3" />
        <polygon points="50,8 86,29 86,71 50,92 14,71 14,29" stroke="#24211D" strokeWidth="1.2" fill="none" />
      </svg>
    );
  }

  return (
    <svg
      viewBox="0 0 100 100"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      className={`${currentSize} ${className} shrink-0`}
      aria-label="Prism Loop Logo"
    >
      {/* Flat Paper, Ochre & Celadon Seal Facets (Zero Red / Zero Neon Gradients) */}
      <polygon points="50,8 14,29 32,40 50,50" fill="#D9A74A" />
      <polygon points="14,29 14,71 32,55 32,40" fill="#B57C14" />
      <polygon points="14,71 50,92 32,55" fill="#8A5D0E" />
      <polygon points="50,8 86,29 68,40 50,50" fill="#E5DEC9" />
      <polygon points="86,29 86,71 68,55 68,40" fill="#528770" />
      <polygon points="86,71 50,92 68,55" fill="#3D6B58" />
      <polygon points="50,50 32,40 32,55 50,92 68,55 68,40" fill="#24211D" />

      {/* Crisp Hairline Facet Dividers */}
      <polygon points="50,8 86,29 86,71 50,92 14,71 14,29" stroke="#FFFDF9" strokeOpacity="0.65" strokeWidth="1.2" fill="none" />
      <line x1="50" y1="8" x2="50" y2="92" stroke="#FFFDF9" strokeOpacity="0.4" strokeWidth="0.9" />
      <line x1="14" y1="29" x2="86" y2="71" stroke="#FFFDF9" strokeOpacity="0.4" strokeWidth="0.9" />
      <line x1="14" y1="71" x2="86" y2="29" stroke="#FFFDF9" strokeOpacity="0.4" strokeWidth="0.9" />
    </svg>
  );
};
