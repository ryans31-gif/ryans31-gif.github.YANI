import type { StreamEvent } from "../core/types";

const STREAM_EVENTS = new Set(["start", "token", "complete", "error"]);

function parseBlock(block: string): StreamEvent | undefined {
  let eventName = "";
  const dataLines: string[] = [];
  for (const line of block.split(/\r?\n/u)) {
    if (line.startsWith("event:")) {
      eventName = line.slice(6).trim();
    } else if (line.startsWith("data:")) {
      dataLines.push(line.slice(5).trimStart());
    }
  }
  if (!STREAM_EVENTS.has(eventName) || dataLines.length === 0) {
    return undefined;
  }
  const parsed: unknown = JSON.parse(dataLines.join("\n"));
  if (typeof parsed !== "object" || parsed === null || Array.isArray(parsed)) {
    throw new Error("SSE event data must be a JSON object");
  }
  return {
    event: eventName as StreamEvent["event"],
    data: parsed as Readonly<Record<string, unknown>>,
  };
}

export class SseParser {
  private buffer = "";

  public push(chunk: string): StreamEvent[] {
    this.buffer += chunk.replaceAll("\r\n", "\n");
    const blocks = this.buffer.split("\n\n");
    this.buffer = blocks.pop() ?? "";
    return blocks.flatMap((block) => {
      const event = parseBlock(block);
      return event === undefined ? [] : [event];
    });
  }

  public finish(): StreamEvent[] {
    if (!this.buffer.trim()) {
      return [];
    }
    const event = parseBlock(this.buffer);
    this.buffer = "";
    return event === undefined ? [] : [event];
  }
}

export function assembleStream(events: readonly StreamEvent[]): string {
  return events
    .filter((event) => event.event === "token")
    .map((event) => (typeof event.data.delta === "string" ? event.data.delta : ""))
    .join("");
}
