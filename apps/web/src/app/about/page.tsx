export default function AboutPage() {
  return (
    <article className="prose prose-slate max-w-3xl rounded-xl border border-slate-200 bg-white p-6">
      <h1 className="text-2xl font-bold text-[#0f2942]">About JanConnect (जनकनेक्ट)</h1>
      <p className="mt-3 text-sm leading-relaxed text-slate-700">
        JanConnect is an independent, politically neutral civic information platform for India. Its
        mission is to make public development works, budgets, tenders, government schemes, and
        official notices accessible and source-verifiable for ordinary citizens.
      </p>
      <p className="mt-3 text-sm leading-relaxed text-slate-700">
        JanConnect does not represent or impersonate any government body. Every official record links
        directly to its original public source document. Missing financial or timeline data is
        marked explicitly as unavailable rather than estimated.
      </p>
    </article>
  );
}
