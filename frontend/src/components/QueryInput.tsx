import { type FormEvent, type KeyboardEvent, useRef, useState } from "react";
import { Search, X } from "lucide-react";

interface Props {
  onSubmit: (query: string) => void;
  onCancel: () => void;
  isRunning: boolean;
}

export function QueryInput({ onSubmit, onCancel, isRunning }: Props) {
  const [value, setValue] = useState("");
  const inputRef = useRef<HTMLTextAreaElement>(null);

  function handleSubmit(e: FormEvent) {
    e.preventDefault();
    const q = value.trim();
    if (!q || isRunning) return;
    onSubmit(q);
  }

  function handleKeyDown(e: KeyboardEvent<HTMLTextAreaElement>) {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSubmit(e as unknown as FormEvent);
    }
  }

  return (
    <form onSubmit={handleSubmit} className="w-full">
      <div className="relative flex items-end gap-3 rounded-2xl border border-slate-200 bg-white px-4 py-3 shadow-sm focus-within:border-brand-500 focus-within:ring-2 focus-within:ring-brand-500/20 transition-all">
        <textarea
          ref={inputRef}
          value={value}
          onChange={(e) => setValue(e.target.value)}
          onKeyDown={handleKeyDown}
          placeholder="Ask a research question… (Shift+Enter for new line)"
          rows={2}
          disabled={isRunning}
          className="flex-1 resize-none bg-transparent text-slate-800 placeholder-slate-400 outline-none text-base leading-relaxed disabled:opacity-60"
        />

        <div className="flex shrink-0 gap-2">
          {isRunning ? (
            <button
              type="button"
              onClick={onCancel}
              className="flex items-center gap-1.5 rounded-xl bg-red-50 px-4 py-2 text-sm font-medium text-red-600 hover:bg-red-100 transition-colors"
            >
              <X size={16} />
              Cancel
            </button>
          ) : (
            <button
              type="submit"
              disabled={!value.trim()}
              className="flex items-center gap-1.5 rounded-xl bg-brand-600 px-5 py-2 text-sm font-medium text-white hover:bg-brand-700 disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
            >
              <Search size={16} />
              Research
            </button>
          )}
        </div>
      </div>

      <p className="mt-1.5 text-xs text-slate-400 pl-1">
        Powered by Gemini 3.1 Pro · LangGraph · MCP
      </p>
    </form>
  );
}
