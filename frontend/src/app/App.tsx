import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { useState } from "react";
import { BrowserRouter } from "react-router-dom";

import { AppRoutes } from "@/app/router";
import { AuthProvider } from "@/features/auth/AuthProvider";
import { SettingsProvider } from "@/features/settings/SettingsProvider";

export function App() {
  const [queryClient] = useState(() => new QueryClient({ defaultOptions: { queries: { staleTime: 15_000, retry: 1, refetchOnWindowFocus: false }, mutations: { retry: false } } }));
  return <QueryClientProvider client={queryClient}><SettingsProvider><BrowserRouter><AuthProvider><AppRoutes /></AuthProvider></BrowserRouter></SettingsProvider></QueryClientProvider>;
}
