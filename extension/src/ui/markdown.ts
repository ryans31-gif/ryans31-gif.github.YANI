const CODE_FENCE = /```([A-Za-z0-9_-]*)\n([\s\S]*?)```/gu;

export function renderSafeMarkdown(markdown: string): string {
  const rendered: string[] = [];
  let cursor = 0;
  for (const match of markdown.matchAll(CODE_FENCE)) {
    const index = match.index ?? 0;
    rendered.push(renderText(markdown.slice(cursor, index)));
    const language = escapeHtml(match[1] ?? "text");
    const code = highlightCode(match[2] ?? "", language);
    rendered.push(`<pre tabindex="0"><code class="language-${language}">${code}</code></pre>`);
    cursor = index + match[0].length;
  }
  rendered.push(renderText(markdown.slice(cursor)));
  return rendered.join("");
}

function highlightCode(code: string, language: string): string {
  const keywords =
    language === "python"
      ? "and|as|async|await|class|def|elif|else|except|False|finally|for|from|if|import|in|is|None|not|or|pass|raise|return|True|try|while|with|yield"
      : "async|await|break|case|catch|class|const|continue|default|do|else|enum|export|extends|false|finally|for|from|function|if|implements|import|in|interface|let|new|null|private|protected|public|return|static|switch|throw|true|try|type|undefined|var|while";
  const expression = new RegExp(
    `("(?:\\\\.|[^"\\\\])*"|'(?:\\\\.|[^'\\\\])*'|//[^\\n]*|#[^\\n]*|\\b(?:${keywords})\\b)`,
    "gu",
  );
  const rendered: string[] = [];
  let cursor = 0;
  for (const match of code.matchAll(expression)) {
    const index = match.index ?? 0;
    rendered.push(escapeHtml(code.slice(cursor, index)));
    const token = match[0];
    const kind =
      token.startsWith("//") || token.startsWith("#")
        ? "comment"
        : /^["'`]/u.test(token)
          ? "string"
          : "keyword";
    rendered.push(`<span class="token ${kind}">${escapeHtml(token)}</span>`);
    cursor = index + token.length;
  }
  rendered.push(escapeHtml(code.slice(cursor)));
  return rendered.join("");
}

function renderText(value: string): string {
  const lines = escapeHtml(value).split(/\r?\n/u);
  const blocks: string[] = [];
  let listOpen = false;
  for (const line of lines) {
    const heading = /^(#{1,4})\s+(.+)$/u.exec(line);
    const listItem = /^[-*]\s+(.+)$/u.exec(line);
    if (heading !== null) {
      if (listOpen) {
        blocks.push("</ul>");
        listOpen = false;
      }
      const level = (heading[1]?.length ?? 1) + 2;
      blocks.push(`<h${level}>${inline(heading[2] ?? "")}</h${level}>`);
    } else if (listItem !== null) {
      if (!listOpen) {
        blocks.push("<ul>");
        listOpen = true;
      }
      blocks.push(`<li>${inline(listItem[1] ?? "")}</li>`);
    } else if (!line.trim()) {
      if (listOpen) {
        blocks.push("</ul>");
        listOpen = false;
      }
    } else {
      if (listOpen) {
        blocks.push("</ul>");
        listOpen = false;
      }
      blocks.push(`<p>${inline(line)}</p>`);
    }
  }
  if (listOpen) {
    blocks.push("</ul>");
  }
  return blocks.join("");
}

function inline(value: string): string {
  return value
    .replace(/`([^`]+)`/gu, "<code>$1</code>")
    .replace(/\*\*([^*]+)\*\*/gu, "<strong>$1</strong>")
    .replace(/\*([^*]+)\*/gu, "<em>$1</em>");
}

function escapeHtml(value: string): string {
  return value
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}
