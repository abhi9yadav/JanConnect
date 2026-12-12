"use client";

import Link from "next/link";
import { useState } from "react";
import { useAppContext } from "@/components/Providers";
import { API_BASE } from "@/lib/api";

interface CitationItem {
  record_type: string;
  id: string;
  title: string;
  status: string;
  document_date: string | null;
  geographic_scope: string;
  last_updated: string | null;
  source_url: string | null;
  href: string;
}

interface AskResponse {
  grounded: boolean;
  language: string;
  answer: string;
  uncertainty_note: string | null;
  ai_mode: string;
  citations: CitationItem[];
}

const SAMPLE_QUESTIONS = [
  "प्रयागराज में जलापूर्ति या आवास से संबंधित कौन से कार्य दर्ज हैं?",
  "मुझे किसी स्थानीय समस्या की शिकायत कहाँ करनी चाहिए?",
  "What education or healthcare tenders are recorded in Prayagraj?",
];

export default function AskAIPage() {
  const { lang, followedAreas } = useAppContext();
  const [question, setQuestion] = useState("");
  const [loading, setLoading] = useState(false);
  const [response, setResponse] = useState<AskResponse | null>(null);

  async function askQuestion(qText: string) {
    if (!qText.trim()) return;
    setLoading(true);
    try {
      const r = await fetch(`${API_BASE}/ai/ask`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          question: qText,
          language: lang,
          area_id: followedAreas[0]?.id || null,
        }),
      });
      if (r.ok) {
        setResponse((await r.json()) as AskResponse);
      }
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="max-w-3xl space-y-5">
      <div>
        <h1 className="text-xl font-bold text-[#0f2942]">
          {lang === "hi" ? "AI जन सहायक (स्रोत-आधारित)" : "AI Jan Sahayak (Source-Grounded)"}
        </h1>
        <p className="text-xs text-slate-600">
          {lang === "hi"
            ? "उत्तर केवल प्रकाशित और सत्यापित सरकारी अभिलेखों पर आधारित होते हैं। प्रत्येक उत्तर में मूल स्रोत लिंक दिया जाता है।"
            : "Answers are strictly retrieved from published official records with source links, dates, and uncertainty disclosures."}
        </p>
      </div>

      <div className="flex flex-wrap gap-2">
        {SAMPLE_QUESTIONS.map((sq) => (
          <button
            key={sq}
            onClick={() => {
              setQuestion(sq);
              askQuestion(sq);
            }}
            className="rounded-full border border-slate-300 bg-white px-3 py-1.5 text-xs hover:bg-slate-50"
          >
            {sq}
          </button>
        ))}
      </div>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          askQuestion(question);
        }}
        className="flex gap-2"
      >
        <input
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder={
            lang === "hi"
              ? "अपना नागरिक प्रश्न हिंदी या अंग्रेजी में पूछें..."
              : "Ask a question about projects, notices, schemes, or grievances..."
          }
          className="flex-1 rounded-lg border border-slate-300 bg-white px-3 py-2.5 text-sm"
        />
        <button
          type="submit"
          disabled={loading}
          className="rounded-lg bg-emerald-700 px-5 py-2.5 text-sm font-semibold text-white hover:bg-emerald-800"
        >
          {loading ? "..." : lang === "hi" ? "पूछें" : "Ask"}
        </button>
      </form>

      {response && (
        <section className="space-y-4 rounded-xl border border-slate-200 bg-white p-5">
          <div className="whitespace-pre-line text-sm leading-relaxed text-slate-900">
            {response.answer}
          </div>

          {response.uncertainty_note && (
            <div className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-950">
              {response.uncertainty_note}
            </div>
          )}

          {response.citations.length > 0 && (
            <div className="space-y-2 border-t border-slate-100 pt-3">
              <h2 className="text-xs font-bold uppercase text-slate-600">Verified Sources</h2>
              {response.citations.map((c) => (
                <div key={`${c.record_type}-${c.id}`} className="rounded bg-slate-50 p-3 text-xs">
                  <div className="font-semibold text-slate-900">
                    <Link href={c.href} className="underline">
                      {c.title}
                    </Link>
                  </div>
                  <div className="mt-1 text-slate-600">
                    Scope: {c.geographic_scope}
                    {c.document_date ? ` • Date: ${c.document_date}` : ""}
                    {c.last_updated ? ` • Updated: ${c.last_updated.slice(0, 10)}` : ""}
                  </div>
                  {c.source_url && (
                    <a
                      href={c.source_url}
                      target="_blank"
                      rel="noreferrer"
                      className="mt-1 inline-block font-semibold text-emerald-700 underline"
                    >
                      Original Source ↗
                    </a>
                  )}
                </div>
              ))}
            </div>
          )}
        </section>
      )}
    </div>
  );
}
