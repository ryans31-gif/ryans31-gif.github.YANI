import { getJson } from "@/shared/api/http-client";

import type { SystemHealth } from "../model/system-health";

export function getSystemHealth(signal?: AbortSignal) {
  return getJson<SystemHealth>("/health", { signal });
}
