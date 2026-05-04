import { ExternalLink } from "lucide-react";
import type { Source } from "../lib/api";

interface Props {
  sources: Source[];
}

export function SourceList({ sources }: Props) {
  if (!sources.length) return null;

  return (
    <div className="rounded-2xl border border-slate-100 bg-slate-50 p-5">
      <p className="mb-3 text-xs font-semibold uppercase tracking-widest text-slate-400">
        Sources ({sources.length})
      </p>

      <ul className="space-y-3">
        {sources.map((source, i) => (
          <li key={source.url} className="flex items-start gap-3">
            <span className="mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-brand-600 text-[10px] font-bold text-white">
              {i + 1}
            </span>

            <div className="min-w-0">
              <a
                href={source.url}
                target="_blank"
                rel="noopener noreferrer"
                className="group flex items-center gap-1 text-sm font-medium text-brand-700 hover:underline"
              >
                <span className="truncate">{source.title || source.url}</span>
                <ExternalLink
                  size={12}
                  className="shrink-0 opacity-0 group-hover:opacity-100 transition-opacity"
                />
              </a>

              {source.snippet && (
                <p className="mt-0.5 line-clamp-2 text-xs text-slate-500">
                  {source.snippet}
                </p>
              )}

              <p className="mt-0.5 truncate text-xs text-slate-400">{source.url}</p>
            </div>
          </li>
        ))}
      </ul>
    </div>
  );
}
