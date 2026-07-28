import { createContext, useContext, useEffect, useMemo, useState, type ReactNode } from "react";

export type ThemePreference = "dark" | "light" | "system";
export type DetailLevel = "concise" | "balanced" | "detailed";

export interface InterfaceSettings {
  learningMode: boolean;
  detailLevel: DetailLevel;
  streaming: boolean;
  theme: ThemePreference;
  historyLimit: number;
  confirmConsequentialActions: boolean;
  navigationCollapsed: boolean;
  projectNavigationCollapsed: boolean;
  contextCollapsed: boolean;
  selectedModel: string | null;
}

const defaults: InterfaceSettings = {
  learningMode: false,
  detailLevel: "balanced",
  streaming: true,
  theme: "dark",
  historyLimit: 30,
  confirmConsequentialActions: true,
  navigationCollapsed: false,
  projectNavigationCollapsed: false,
  contextCollapsed: false,
  selectedModel: null,
};

const storageKey = "yani.interface-settings";

interface SettingsContextValue {
  settings: InterfaceSettings;
  updateSettings: (patch: Partial<InterfaceSettings>) => void;
  resetSettings: () => void;
}

const SettingsContext = createContext<SettingsContextValue | null>(null);

function restoreSettings(): InterfaceSettings {
  try {
    const value = localStorage.getItem(storageKey);
    return value ? { ...defaults, ...(JSON.parse(value) as Partial<InterfaceSettings>) } : defaults;
  } catch {
    return defaults;
  }
}

export function SettingsProvider({ children }: { children: ReactNode }) {
  const [settings, setSettings] = useState<InterfaceSettings>(restoreSettings);
  useEffect(() => {
    localStorage.setItem(storageKey, JSON.stringify(settings));
    document.documentElement.dataset.theme = settings.theme;
  }, [settings]);
  const value = useMemo<SettingsContextValue>(
    () => ({
      settings,
      updateSettings: (patch) => setSettings((current) => ({ ...current, ...patch })),
      resetSettings: () => setSettings(defaults),
    }),
    [settings],
  );
  return <SettingsContext.Provider value={value}>{children}</SettingsContext.Provider>;
}

export function useSettings(): SettingsContextValue {
  const value = useContext(SettingsContext);
  if (!value) throw new Error("useSettings must be used within SettingsProvider");
  return value;
}
