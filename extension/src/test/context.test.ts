import { describe, expect, it } from "vitest";

import { ContextCollector } from "../context/collector";
import { IgnoreRules } from "../context/ignoreRules";
import { detectSecrets, redactSecrets } from "../context/secretScanner";

describe("workspace context", () => {
  it("respects built-in, git, Yani, and user exclusions", () => {
    const rules = new IgnoreRules([
      { name: ".gitignore", content: "generated/**" },
      { name: ".yaniignore", content: "private-notes.md" },
      { name: "user", content: "fixtures/**" },
    ]);
    for (const path of [
      ".env",
      "src/.env.local",
      "node_modules/pkg/index.js",
      "generated/client.ts",
      "private-notes.md",
      "fixtures/sample.ts",
      "backup.sql",
    ]) {
      expect(rules.isIgnored(path), path).toBe(true);
    }
    expect(rules.isIgnored("src/service.ts")).toBe(false);
  });

  it("detects and redacts secret values without exposing them", () => {
    const fakeJwt = ["eyJabc", "def", "ghi"].join(".");
    const input = `api_key=super-secret-value\nAuthorization: Bearer ${fakeJwt}`;
    expect(detectSecrets(input).map((finding) => finding.kind)).toContain("generic secret");
    const redacted = redactSecrets(input);
    expect(redacted.content).not.toContain("super-secret-value");
    expect(redacted.content).not.toContain(fakeJwt);
    expect(redacted.findings.length).toBeGreaterThan(0);
  });

  it("collects selection/current context within limits and disables it when untrusted", () => {
    const trusted = new ContextCollector(new IgnoreRules([]), {
      trusted: true,
      maxFiles: 2,
      maxFileSize: 1000,
    });
    const selection = trusted.collect({
      mode: "selection",
      selection: {
        relativePath: "src/app.ts",
        language: "typescript",
        content: "const token = 'safe-example';",
        selectedContent: "token",
        selection: { start: { line: 0, character: 6 }, end: { line: 0, character: 11 } },
      },
    });
    expect(selection.summary.includedFiles).toEqual(["src/app.ts"]);
    expect(selection.items[0]?.selectedContent).toBe("token");

    const restricted = new ContextCollector(new IgnoreRules([]), {
      trusted: false,
      maxFiles: 2,
      maxFileSize: 1000,
    }).collect({ mode: "currentFile", currentFile: selection.items[0] });
    expect(restricted.items).toEqual([]);
    expect(restricted.summary.excludedFiles[0]).toContain("Restricted Mode");
  });
});
