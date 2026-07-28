const BUILT_IN_PATTERNS = [
  ".git/**",
  "**/.git/**",
  ".env",
  ".env.*",
  "**/.env",
  "**/.env.*",
  "**/*credentials*",
  "**/*.pem",
  "**/*.key",
  "**/*.p12",
  "**/*.pfx",
  "node_modules/**",
  "**/node_modules/**",
  ".venv/**",
  "**/.venv/**",
  "venv/**",
  "**/venv/**",
  "dist/**",
  "**/dist/**",
  "build/**",
  "**/build/**",
  "coverage/**",
  "**/coverage/**",
  "**/*.sqlite",
  "**/*.sqlite3",
  "**/*.db",
  "**/*.dump",
  "**/*.sql",
];

const BINARY_EXTENSIONS = new Set([
  ".7z",
  ".avi",
  ".bin",
  ".class",
  ".dll",
  ".dmg",
  ".doc",
  ".docx",
  ".exe",
  ".gif",
  ".gz",
  ".ico",
  ".jar",
  ".jpeg",
  ".jpg",
  ".mov",
  ".mp3",
  ".mp4",
  ".o",
  ".pdf",
  ".png",
  ".so",
  ".tar",
  ".wasm",
  ".webp",
  ".woff",
  ".woff2",
  ".zip",
]);

export interface IgnoreSource {
  name: ".gitignore" | ".yaniignore" | "user";
  content: string;
}

interface Rule {
  negate: boolean;
  expression: RegExp;
}

export class IgnoreRules {
  private readonly builtIn = BUILT_IN_PATTERNS.map(toRule);
  private readonly configurable: Rule[];

  public constructor(sources: readonly IgnoreSource[]) {
    this.configurable = sources.flatMap((source) => parseRules(source.content));
  }

  public isIgnored(relativePath: string): boolean {
    const normalized = normalizePath(relativePath);
    const suffix = normalized.slice(normalized.lastIndexOf(".")).toLowerCase();
    if (BINARY_EXTENSIONS.has(suffix) || this.builtIn.some((rule) => rule.expression.test(normalized))) {
      return true;
    }
    let ignored = false;
    for (const rule of this.configurable) {
      if (rule.expression.test(normalized)) {
        ignored = !rule.negate;
      }
    }
    return ignored;
  }
}

function parseRules(content: string): Rule[] {
  return content.split(/\r?\n/u).flatMap((rawLine) => {
    const line = rawLine.trim();
    if (!line || line.startsWith("#")) {
      return [];
    }
    return [toRule(line)];
  });
}

function toRule(pattern: string): Rule {
  const negate = pattern.startsWith("!");
  let normalized = normalizePath(negate ? pattern.slice(1) : pattern);
  if (normalized.startsWith("/")) {
    normalized = normalized.slice(1);
  }
  if (normalized.endsWith("/")) {
    normalized += "**";
  }
  if (!normalized.includes("/")) {
    normalized = `**/${normalized}`;
  }
  const globstarPrefix = normalized.startsWith("**/");
  if (globstarPrefix) {
    normalized = normalized.slice(3);
  }
  const escaped = normalized
    .replace(/[.+^${}()|[\]\\]/gu, "\\$&")
    .replaceAll("**", "\u0000")
    .replaceAll("*", "[^/]*")
    .replaceAll("?", "[^/]")
    .replaceAll("\u0000", ".*");
  return {
    negate,
    expression: new RegExp(`^${globstarPrefix ? "(?:.*/)?" : ""}${escaped}$`, "u"),
  };
}

function normalizePath(value: string): string {
  return value.replaceAll("\\", "/").replace(/^\.\//u, "");
}
