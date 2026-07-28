export interface SecretFinding {
  kind: string;
  start: number;
  end: number;
}

const SECRET_PATTERNS: readonly { kind: string; expression: RegExp }[] = [
  { kind: "private key", expression: /-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----/giu },
  { kind: "JWT", expression: /\beyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\b/gu },
  { kind: "AWS access key", expression: /\bAKIA[0-9A-Z]{16}\b/gu },
  { kind: "GitHub token", expression: /\b(?:ghp|github_pat)_[A-Za-z0-9_]{20,}\b/gu },
  { kind: "generic secret", expression: /\b(?:api[_-]?key|secret|password|access[_-]?token)\b\s*[:=]\s*["']?[^\s"']{8,}/giu },
  { kind: "credential URL", expression: /[a-z][a-z0-9+.-]*:\/\/[^\s:/@]+:[^\s@]+@/giu },
];

export function detectSecrets(content: string): SecretFinding[] {
  const findings: SecretFinding[] = [];
  for (const { kind, expression } of SECRET_PATTERNS) {
    expression.lastIndex = 0;
    for (const match of content.matchAll(expression)) {
      if (match.index !== undefined) {
        findings.push({ kind, start: match.index, end: match.index + match[0].length });
      }
    }
  }
  return findings.sort((left, right) => left.start - right.start || right.end - left.end);
}

export function redactSecrets(content: string): { content: string; findings: SecretFinding[] } {
  const findings = detectSecrets(content);
  let redacted = content;
  const nonOverlapping: SecretFinding[] = [];
  let previousEnd = -1;
  for (const finding of findings) {
    if (finding.start >= previousEnd) {
      nonOverlapping.push(finding);
      previousEnd = finding.end;
    }
  }
  for (const finding of [...nonOverlapping].reverse()) {
    redacted = `${redacted.slice(0, finding.start)}[REDACTED ${finding.kind}]${redacted.slice(finding.end)}`;
  }
  return { content: redacted, findings: nonOverlapping };
}
