import { BookOpen } from "lucide-react";
import { AgentStatus } from "./components/AgentStatus";
import { QueryInput } from "./components/QueryInput";
import { ResultDisplay } from "./components/ResultDisplay";
import { SourceList } from "./components/SourceList";
import { useResearch } from "./hooks/useResearch";

export default function App() {
  const { status, agents, result, error, sources, run, cancel, reset } =
    useResearch();

  const isRunning = status === "running";

  return (
    <div className="min-h-screen bg-gradient-to-b from-slate-50 to-white">
      {/* Header */}
      <header className="border-b border-slate-100 bg-white/80 backdrop-blur-sm sticky top-0 z-10">
        <div className="mx-auto flex max-w-3xl items-center gap-3 px-4 py-3">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-brand-600">
            <BookOpen size={16} className="text-white" />
          </div>
          <div>
            <h1 className="text-sm font-semibold text-slate-800">
              Research Assistant
            </h1>
            <p className="text-xs text-slate-400">
              Multi-agent · LangGraph · Google ADK · MCP
            </p>
          </div>

          {status !== "idle" && (
            <button
              onClick={reset}
              className="ml-auto text-xs text-slate-400 hover:text-slate-600 transition-colors"
            >
              New search
            </button>
          )}
        </div>
      </header>

      {/* Main */}
      <main className="mx-auto max-w-3xl space-y-6 px-4 py-8">
        <QueryInput onSubmit={run} onCancel={cancel} isRunning={isRunning} />

        {/* Pipeline status */}
        <AgentStatus agents={agents} />

        {/* Error */}
        {error && (
          <div className="rounded-2xl border border-red-200 bg-red-50 px-5 py-4 text-sm text-red-700">
            <strong>Error:</strong> {error}
          </div>
        )}

        {/* Answer */}
        {result?.answer && <ResultDisplay answer={result.answer} />}

        {/* Sources */}
        {sources.length > 0 && <SourceList sources={sources} />}

        {/* Empty state */}
        {status === "idle" && (
          <div className="py-12 text-center text-slate-400">
            <BookOpen size={40} className="mx-auto mb-3 opacity-30" />
            <p className="text-sm">
              Ask any research question — the assistant will search, retrieve,
              and synthesize an answer with sources.
            </p>
          </div>
        )}
      </main>
    </div>
  );
}
