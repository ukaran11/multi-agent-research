import ReactMarkdown from "react-markdown";

interface Props {
  answer: string;
}

export function ResultDisplay({ answer }: Props) {
  if (!answer) return null;

  return (
    <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
      <div className="prose max-w-none text-slate-700 leading-relaxed">
        <ReactMarkdown>{answer}</ReactMarkdown>
      </div>
    </div>
  );
}
