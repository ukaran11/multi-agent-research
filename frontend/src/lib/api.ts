export interface Source {
  title: string;
  url: string;
  snippet: string;
}

export type AgentName = "supervisor" | "search" | "retrieval" | "summarization";

export interface AgentUpdate {
  agent: AgentName;
  status: "running" | "done";
}

export interface ResearchResult {
  answer: string;
  sources: Source[];
}

export type StreamEvent =
  | { type: "agent_update"; data: AgentUpdate }
  | { type: "result"; data: ResearchResult }
  | { type: "error"; data: { message: string } }
  | { type: "done" };

/**
 * POST /api/research and yield parsed SSE events.
 */
export async function* streamResearch(
  query: string,
  signal: AbortSignal
): AsyncGenerator<StreamEvent> {
  const response = await fetch("/api/research", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ query }),
    signal,
  });

  if (!response.ok) {
    throw new Error(`HTTP ${response.status}: ${response.statusText}`);
  }

  const reader = response.body!.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;

      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split("\n");
      buffer = lines.pop() ?? "";

      let eventType = "";
      for (const line of lines) {
        if (line.startsWith("event: ")) {
          eventType = line.slice(7).trim();
        } else if (line.startsWith("data: ")) {
          const raw = line.slice(6).trim();
          if (!raw) continue;

          if (eventType === "agent_update") {
            yield { type: "agent_update", data: JSON.parse(raw) };
          } else if (eventType === "result") {
            yield { type: "result", data: JSON.parse(raw) };
          } else if (eventType === "error") {
            yield { type: "error", data: JSON.parse(raw) };
          } else if (eventType === "done") {
            yield { type: "done" };
            return;
          }
          eventType = "";
        }
      }
    }
  } finally {
    reader.releaseLock();
  }
}
