import { CheckCircle, Circle, Loader } from "lucide-react";
import type { AgentState } from "../hooks/useResearch";

const AGENT_LABELS: Record<string, string> = {
  supervisor: "Supervisor",
  search: "Web Search",
  retrieval: "Retrieval",
  summarization: "Summarization",
};

const AGENT_DESCRIPTIONS: Record<string, string> = {
  supervisor: "Routing query to specialized agents",
  search: "Searching the web for relevant sources",
  retrieval: "Fetching full document content",
  summarization: "Synthesizing final answer",
};

interface Props {
  agents: AgentState[];
}

export function AgentStatus({ agents }: Props) {
  const active = agents.some((a) => a.status !== "pending");
  if (!active) return null;

  return (
    <div className="rounded-2xl border border-slate-100 bg-slate-50 p-5">
      <p className="mb-3 text-xs font-semibold uppercase tracking-widest text-slate-400">
        Pipeline
      </p>

      <div className="relative">
        {/* Connecting line */}
        <div className="absolute left-[11px] top-3 bottom-3 w-px bg-slate-200" />

        <ul className="space-y-4">
          {agents.map((agent) => (
            <li key={agent.name} className="flex items-start gap-3">
              <span className="mt-0.5 shrink-0">
                {agent.status === "done" ? (
                  <CheckCircle size={20} className="text-green-500" />
                ) : agent.status === "running" ? (
                  <Loader size={20} className="animate-spin text-brand-500" />
                ) : (
                  <Circle size={20} className="text-slate-300" />
                )}
              </span>

              <div>
                <p
                  className={`text-sm font-medium leading-tight ${
                    agent.status === "pending"
                      ? "text-slate-400"
                      : agent.status === "running"
                        ? "text-brand-700"
                        : "text-slate-800"
                  }`}
                >
                  {AGENT_LABELS[agent.name] ?? agent.name}
                </p>
                {agent.status !== "pending" && (
                  <p className="text-xs text-slate-400">
                    {AGENT_DESCRIPTIONS[agent.name]}
                  </p>
                )}
              </div>
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}
