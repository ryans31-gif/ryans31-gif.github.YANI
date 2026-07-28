import { describe, expect, it } from "vitest";

import { renderSafeMarkdown } from "../ui/markdown";

describe("safe Markdown rendering", () => {
  it("renders code blocks and escapes unsafe HTML", () => {
    const rendered = renderSafeMarkdown(
      '# Result\n<script>alert("unsafe")</script>\n```ts\nconst answer = 42;\n```',
    );
    expect(rendered).toContain("<h3>Result</h3>");
    expect(rendered).toContain('<code class="language-ts">');
    expect(rendered).toContain('<span class="token keyword">const</span>');
    expect(rendered).not.toContain("<script>");
    expect(rendered).toContain("&lt;script&gt;");
  });
});
