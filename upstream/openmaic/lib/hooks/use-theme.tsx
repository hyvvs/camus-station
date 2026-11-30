'use client';

import { createContext, useContext, useEffect, useState, ReactNode } from 'react';

type Theme = 'light' | 'dark' | 'system';

interface ThemeContextType {
  theme: Theme;
  setTheme: (theme: Theme) => void;
  resolvedTheme: 'light' | 'dark';
}

const ThemeContext = createContext<ThemeContextType | undefined>(undefined);

export function ThemeProvider({ children }: { children: ReactNode }) {
  const [theme, setThemeState] = useState<Theme>('system');
  const [systemTheme, setSystemTheme] = useState<'light' | 'dark'>('light');
  // The document already carries the stored theme (the layout's pre-paint
  // script); it is not touched until the stored theme has been read here, or
  // the defaults above would flash a dark page light.
  const [loaded, setLoaded] = useState(false);

  const resolvedTheme = theme === 'system' ? systemTheme : theme;

  // Hydrate from localStorage after mount (avoids SSR mismatch)
  /* eslint-disable react-hooks/set-state-in-effect -- Hydration from localStorage must happen in effect */
  useEffect(() => {
    const stored = localStorage.getItem('theme') as Theme | null;
    if (stored && ['light', 'dark', 'system'].includes(stored)) {
      setThemeState(stored);
    }
    setSystemTheme(window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light');
    setLoaded(true);
  }, []);
  /* eslint-enable react-hooks/set-state-in-effect */

  // Apply theme to document
  useEffect(() => {
    if (!loaded || document.documentElement.dataset.mergeNative) return;
    const root = document.documentElement;
    if (resolvedTheme === 'dark') {
      root.classList.add('dark');
    } else {
      root.classList.remove('dark');
    }
  }, [loaded, resolvedTheme]);

  // Listen to system theme changes
  useEffect(() => {
    const mediaQuery = window.matchMedia('(prefers-color-scheme: dark)');
    const handleChange = () => {
      setSystemTheme(mediaQuery.matches ? 'dark' : 'light');
    };
    mediaQuery.addEventListener('change', handleChange);
    return () => mediaQuery.removeEventListener('change', handleChange);
  }, []);

  useEffect(() => {
    const apply = (event: Event) => {
      const detail = (event as CustomEvent<{ theme: string; mode: "light" | "dark" }>).detail;
      if (document.documentElement.dataset.mergeNative) {
        setThemeState(detail.theme === "system" ? "system" : detail.mode);
        setSystemTheme(detail.mode);
      }
    };
    window.addEventListener("merge-desktop:theme-applied", apply);
    return () => window.removeEventListener("merge-desktop:theme-applied", apply);
  }, []);

  // Save theme to localStorage
  const handleSetTheme = (newTheme: Theme) => {
    if (document.documentElement.dataset.mergeNative) {
      window.dispatchEvent(new CustomEvent("merge-desktop:theme-request", { detail: { theme: newTheme, source: "classroom" } }));
      return;
    }
    setThemeState(newTheme);
    localStorage.setItem('theme', newTheme);
  };

  return (
    <ThemeContext.Provider value={{ theme, setTheme: handleSetTheme, resolvedTheme }}>
      {children}
    </ThemeContext.Provider>
  );
}

export function useTheme() {
  const context = useContext(ThemeContext);
  if (!context) {
    throw new Error('useTheme must be used within ThemeProvider');
  }
  return context;
}
