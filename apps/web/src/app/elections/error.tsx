"use client";
import { useAppContext } from "@/components/Providers";
export default function ErrorPage({ reset }: {reset: () => void}) {
  const hi = useAppContext().lang === "hi";
  return <section className="rounded-xl bg-white p-8">
    <h1 className="text-xl font-bold">{hi ? "चुनाव रिकॉर्ड लोड नहीं हो पाए" : "Election records could not be loaded"}</h1>
    <button className="my-5 rounded-lg bg-emerald-800 px-5 py-3 text-white" onClick={reset}>{hi ? "फिर कोशिश करें" : "Try again"}</button>
    <a className="ml-4 underline" href="https://voters.eci.gov.in/">{hi ? "मतदाता सेवाएँ" : "Voter services"} ↗</a>
  </section>;
}
