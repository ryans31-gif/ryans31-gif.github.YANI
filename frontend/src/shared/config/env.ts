const DEFAULT_API_BASE_URL = "/api/v1";
const DEFAULT_APP_NAME = "Yani AI";

function withoutTrailingSlash(value: string) {
  return value.replace(/\/+$/, "");
}

function readOptionalValue(value: string | undefined) {
  const trimmedValue = value?.trim();
  return trimmedValue === "" ? undefined : trimmedValue;
}

export const env = Object.freeze({
  apiBaseUrl: withoutTrailingSlash(
    readOptionalValue(import.meta.env.VITE_API_BASE_URL) ?? DEFAULT_API_BASE_URL,
  ),
  appName:
    readOptionalValue(import.meta.env.VITE_APP_NAME) ?? DEFAULT_APP_NAME,
});
