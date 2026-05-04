import { useCallback, useRef, useState } from "react";
import { streamResearch, type AgentName, type ResearchResult, type Source } from "../lib/api";

export type PipelineStatus = "idle" | "running" | "done" | "error";

export interface AgentState {
  name: AgentName;
  status: "pending" | "running" | "done";
}

const AGENT_ORDER: AgentName[] = ["supervisor", "search", "retrieval", "summarization"];

const initialAgents = (): AgentState[] =>
  AGENT_ORDER.map((name) => ({ name, status: "pending" }));

export function useResearch() {
  const [status, setStatus] = useState<PipelineStatus>("idle");
  const [agents, setAgents] = useState<AgentState[]>(initialAgents());
  const [result, setResult] = useState<ResearchResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [sources, setSources] = useState<Source[]>([]);

  const abortRef = useRef<AbortController | null>(null);

  const run = useCallback(async (query: string) => {
    // Cancel any in-flight request
    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;

    setStatus("running");
    setAgents(initialAgents());
    setResult(null);
    setError(null);
    setSources([]);

    try {
      for await (const event of streamResearch(query, controller.signal)) {
        if (event.type === "agent_update") {
          const { agent, status: agentStatus } = event.data;
          setAgents((prev: AgentState[]) =>
            prev.map((a: AgentState) =>
              a.name === agent
                ? { ...a, status: agentStatus === "done" ? "done" : "running" }
                : a
            )
          );
        } else if (event.type === "result") {
          setResult(event.data);
          setSources(event.data.sources);
        } else if (event.type === "error") {
          setError(event.data.message);
          setStatus("error");
          return;
        } else if (event.type === "done") {
          break;
        }
      }
      setStatus("done");
    } catch (err) {
      if ((err as Error).name !== "AbortError") {
        setError((err as Error).message ?? "Unknown error");
        setStatus("error");
      }
    }
  }, []);

  const cancel = useCallback(() => {
    abortRef.current?.abort();
    setStatus("idle");
  }, []);

  const reset = useCallback(() => {
    abortRef.current?.abort();
    setStatus("idle");
    setAgents(initialAgents());
    setResult(null);
    setError(null);
    setSources([]);
  }, []);

  return { status, agents, result, error, sources, run, cancel, reset };
}
