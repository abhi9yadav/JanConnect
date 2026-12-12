"use client";

import SeatPanel from "./SeatPanel";
import Link from "next/link";
import { useEffect, useState } from "react";
import { useAppContext } from "@/components/Providers";
import type { GeoEntity } from "@/lib/api";

type Parliament = { id:string; code:string; name:string };
export type Seat = { district_key:string; district_name:string; district_hi:string|null; name_hi:string|null; community_id:string|null; mapping_url:string; id:string; code:string; name:string; parliament:Parliament; source:{url:string;updated:string|null} };
type Candidate = { id:string; name:string; party:string|null; assembly_code:string|null; assembly_name:string|null; votes:number|null; year:number; parliament:Parliament;
  register_id:string; source_url:string; captured_at:string; source_updated:string|null };
export type Directory = { district:string; items:Seat[]; candidates:Candidate[] };
type Props = { districts:GeoEntity[]; area?:GeoEntity; data:Directory|null; seat?:Seat; profile?:Candidate };
const box = "rounded-2xl border border-slate-200 bg-white p-5 sm:p-6";
const action = "text-sm font-semibold text-emerald-800 underline underline-offset-4";
const heading = "text-xl font-bold tracking-tight text-[#0f2942]";

export default function ElectionDesk({districts, area, data, seat, profile}:Props) {
  const {lang, isFollowed, followArea, unfollowArea} = useAppContext();
  const t = (hi:string,en:string) => lang === "hi" ? hi : en;
  const [size,setSize] = useState(24);
  const [url,setUrl] = useState("");
  useEffect(()=>setUrl(window.location.href),[]);
  const [query,setQuery] = useState("");
  const [selected,setSelected] = useState<string[]>([]);
  const [share,setShare] = useState("");
  const root = "/elections/" + (data?.district || "");
  const name = area && t(area.name_hi || area.name_en,area.name_en);
  const date = (s:string) => new Intl.DateTimeFormat(lang === "hi" ? "hi-IN" : "en-IN",
    {dateStyle:"medium",timeZone:"Asia/Kolkata"}).format(new Date(s));
  const seats = (data?.items || []).filter(s =>
    [s.code,s.name,s.name_hi || "",s.district_name,s.district_hi || "",s.parliament.name].some(value => value.toLowerCase().includes(query.trim().toLowerCase())))
    .sort((a,b)=>Number(a.code)-Number(b.code));
  const registers = new Map<string,Candidate[]>();
  for(const c of data?.candidates || []) {
    if(c.assembly_code && !profile && c.assembly_code !== seat?.code) continue;
    if(seat && seat.parliament.id !== c.parliament.id) continue;
    if(profile && profile.register_id !== c.register_id) continue;
    if(!registers.has(c.register_id)) registers.set(c.register_id,[]);
    registers.get(c.register_id)!.push(c);
  }
  const services = [
    [t("मतदाता पंजीकरण","Voter registration"),"https://voters.eci.gov.in/"],
    [t("मतदाता सूची और मतदान केंद्र","Electoral roll & polling station"),"https://electoralsearch.eci.gov.in/"],
    [t("चुनाव की घोषणाएँ और तिथियाँ","Announcements & dates"),"https://www.eci.gov.in/press-releases"],
    [t("नामांकन और शपथपत्र","Nominations & affidavits"),"https://www.eci.gov.in/affidavit-portal"],
    [t("चुनाव परिणाम","Election results"),"https://results.eci.gov.in/"],
    [t("मतदान कैसे करें","How to vote"),"https://www.eci.gov.in/faq/en/how-to-vote/"],
  ];
  async function copy() {
    try { await navigator.clipboard.writeText(location.href); setShare(t("लिंक कॉपी हुआ","Link copied")); }
    catch { setShare(location.href); }
  }
  const unknown = t("जानकारी उपलब्ध नहीं है","Information unavailable");
  return <div lang={lang} className="space-y-5">
    <section className="relative isolate overflow-hidden rounded-2xl bg-[#102f45] p-6 text-white sm:p-9">
      <svg aria-hidden="true" viewBox="0 0 270 200" className="absolute right-4 top-1/2 -z-10 hidden w-60 -translate-y-1/2 md:block">
        <circle cx="142" cy="102" r="88" fill="#16465a"/>
        <path d="M40 169h201M30 178h180" stroke="#5a9e9b" strokeWidth="2"/>
        <path d="M65 102h139v66H65z" fill="#3eb39d"/><path d="M204 102l26-20v65l-26 21" fill="#198473"/>
        <path d="M65 102l26-20h139l-26 20" fill="#9de3cf"/>
        <path d="M107 92h84" stroke="#102f45" strokeWidth="6" strokeLinecap="round"/>
        <g transform="rotate(-12 148 74)"><rect x="119" y="20" width="62" height="71" rx="4" fill="#fff7de"/>
        <path d="M136 51l10 10 20-23" fill="none" stroke="#12836d" strokeWidth="6" strokeLinecap="round"/></g>
        <circle cx="134" cy="135" r="16" fill="#e0fff6"/><path d="M127 135l5 5 10-11" fill="none" stroke="#12836d" strokeWidth="4"/>
      </svg>
      <div className="space-y-3 md:mr-64">
        <div className="flex flex-wrap items-center gap-3 text-sm text-emerald-200">
          <Link href="/elections">{t("चुनाव केंद्र","Election centre")}</Link>
          {name && <Link href={root}>/ {name}</Link>}
        </div>
        <h1 className="text-3xl font-bold tracking-tight sm:text-4xl">{profile?.name || (seat && t(seat.name_hi || seat.name,seat.name)) || t("अपना विधानसभा क्षेत्र चुनें","Find your assembly constituency")}</h1>
        <p className="text-sm leading-6 text-slate-200">{profile ? (profile.assembly_code ? t("विधानसभा परिणाम","Assembly results") : t("लोकसभा व्यय रजिस्टर","Lok Sabha expenditure register")) + " · " + profile.year :
          seat ? t("विधानसभा","Assembly") + " " + seat.code + "  /  " + t("लोकसभा","Lok Sabha") + " " + seat.parliament.code + " · " + seat.parliament.name :
          t("क्षेत्र की जानकारी, पुराने चुनाव रिकॉर्ड और मतदाता सेवाएँ देखें।","Explore local seats, historical registers and official voter services.")}</p>
        <div className="flex flex-wrap items-center gap-3">
          {seat && <button className="rounded-lg bg-emerald-200 px-4 py-2 font-semibold text-slate-900"
            onClick={()=>isFollowed(seat.id) ? unfollowArea(seat.id) : followArea({id:seat.id,name_en:seat.name,name_hi:null,entity_type:"ASSEMBLY_CONSTITUENCY"})}>
            {isFollowed(seat.id) ? t("फ़ॉलो हटाएँ","Unfollow area") : t("क्षेत्र फ़ॉलो करें","Follow area")}</button>}
          <button className="rounded-lg border border-white/40 px-4 py-2 text-sm" onClick={copy}>{t("लिंक कॉपी करें","Copy link")}</button>
          {url && <a className="rounded-lg bg-emerald-600 px-4 py-2 text-sm font-bold text-white" href={"https://wa.me/?text="+encodeURIComponent(document.title+" "+url)} target="_blank" rel="noopener noreferrer">WhatsApp ↗</a>}
          <span role="status" className="break-all text-sm">{share}</span>
        </div>
      </div>
    </section>
    <div className="grid min-w-0 items-start gap-5 lg:grid-cols-[minmax(0,1fr)_310px]">
      <div className="min-w-0 space-y-5">
        {!seat && !profile && <section className={box}>
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2 className={heading}>{name || t("ज़िला","District")}</h2>
            <select aria-label={t("ज़िला चुनें","Select district")} className="rounded-lg border border-slate-300 p-2" value={data?.district || ""}
              onChange={e=>location.assign("/elections/"+encodeURIComponent(e.target.value))}>
              <option value="" disabled>{t("ज़िला चुनें","Select district")}</option>
              {districts.map(d=><option key={d.id} value={d.canonical_key.slice(9)}>{t(d.name_hi || d.name_en,d.name_en)}</option>)}
            </select>
          </div>
          {data && <>
            <input type="search" value={query} onChange={e=>{setQuery(e.target.value);setSize(24)}}
              className="my-4 w-full rounded-lg border border-slate-300 bg-slate-50 px-4 py-3"
              aria-label={t("क्षेत्र खोजें","Search seats")} placeholder={t("नाम या क्षेत्र संख्या से खोजें","Search by name or seat number")}/>
            <p className="mb-2 text-xs font-semibold text-slate-600">{seats.length} {t("विधानसभा क्षेत्र","assembly constituencies")} · {new Set(seats.map(s=>s.district_key)).size} {t("ज़िले","districts")}</p>
            {!seats.length && <p role="status">{t("कोई क्षेत्र नहीं मिला।","No matching seats.")}</p>}
            <div className="divide-y divide-slate-100">{seats.slice(0,size).map(s=><Link prefetch={false} key={s.id} href={"/elections/"+s.district_key+"/seat/"+s.code}
              className="flex items-center gap-4 rounded-md py-3 hover:bg-emerald-50">
              <span className="rounded-lg bg-emerald-50 px-3 py-2 font-mono font-semibold text-emerald-900">{s.code}</span>
              <span className="flex-1"><strong>{t(s.name_hi || s.name,s.name)}</strong><span className="block text-sm text-slate-600">{t(s.district_hi || s.district_name,s.district_name)} · {t("लोकसभा","Lok Sabha")} · {s.parliament.name}</span></span>
              <span className="text-xl text-emerald-800">→</span></Link>)}</div>
            {seats.length>size && <button className={action+" mt-4"} onClick={()=>setSize(size+24)}>{t("और क्षेत्र देखें","Show more seats")} ↓</button>}
          </>}
        </section>}
        {seat && <section className={box}>
          <h2 className={heading}>{t("विधानसभा चुनाव","Assembly election")}</h2>
          <Link className={"mt-3 inline-block "+action} href={"/area/"+seat.id}>
            {t("क्षेत्र की परियोजनाएँ, सूचनाएँ और योजनाएँ","Local projects, notices and schemes")} →
          </Link>
          <p className="my-3 text-sm">{t("आगामी चुनाव की सत्यापित तिथियाँ और प्रत्याशी सूची यहाँ उपलब्ध नहीं हैं।","Verified upcoming dates and candidate lists are unavailable here.")}</p>
          <a className={action} href={seat.source.url}>{t("क्षेत्र का स्रोत","Constituency source")} ↗</a>
          {seat.mapping_url!==seat.source.url && <a className={action+" ml-3"} href={seat.mapping_url}>{t("लोकसभा मानचित्रण","Parliamentary mapping")} ↗</a>}
          {seat.source.updated && <span className="ml-3 text-sm text-slate-600">{date(seat.source.updated)}</span>}
        </section>}
        {seat && <SeatPanel seat={seat} key={seat.id}/>}
        {seat && !registers.size && <p className={box}>{t("इस लोकसभा क्षेत्र का पुराना रजिस्टर उपलब्ध नहीं है।","No historical register is available for this parliamentary seat.")}</p>}
        {Array.from(registers).map(([id,entries])=>{
          const first = entries[0];
          const assembly = !!first.assembly_code;
          const chosen = profile ? [profile] : entries.filter(c=>selected.includes(c.id));
          return <section key={id} className={box}>
            <p className="mb-2 text-xs font-bold uppercase tracking-wider text-emerald-800">{t("पुराना रिकॉर्ड","Historical record")} · {first.year}</p>
            <h2 className={heading}>{assembly ? first.assembly_name+" · "+t("विधानसभा","Assembly")+" "+first.assembly_code : first.parliament.name+" · "+t("लोकसभा","Lok Sabha")+" "+first.parliament.code}</h2>
            <p className="my-3 text-sm text-slate-600">{assembly ? t("निर्वाचन आयोग के ऐतिहासिक परिणाम। सूची में नोटा शामिल नहीं है।","Historical ECI result extract. NOTA is excluded. Check the source for the complete return.") : t("नाम और दल ज़िला प्रशासन के चुनाव व्यय रजिस्टर से हैं। ये आगामी विधानसभा चुनाव के प्रत्याशी नहीं दर्शाते हैं।","Names and parties come from the district expenditure register. This list covers a past parliamentary election only.")}</p>
            {!profile && <>
              <div className="my-4 flex items-center justify-between gap-2 rounded-lg bg-slate-100 p-3 text-sm font-medium">
                {t("तुलना के लिए 2 या 3 चुनें","Select 2 or 3 to compare")}
                <button className={action} onClick={()=>setSelected([])}>{t("हटाएँ","Clear")} ({chosen.length}/3)</button>
              </div>
              {entries.map(c=><div key={c.id} className="flex items-center gap-3 border-b border-slate-100 py-3">
                <input type="checkbox" className="h-5 w-5 accent-emerald-700" aria-label={t("तुलना","Compare")+" "+c.name}
                  checked={selected.includes(c.id)} disabled={chosen.length>=3 && !selected.includes(c.id)}
                  onChange={e=>setSelected(e.target.checked ? [...chosen.map(x=>x.id),c.id] : selected.filter(x=>x!==c.id))}/>
                <Link className="flex-1 text-sm hover:underline" href={root+"/candidate/"+c.id}>
                  <strong>{c.name}</strong><span className="block text-slate-600">{c.party ?? unknown}{c.votes!==null && <b className="ml-2 text-emerald-800">{c.votes.toLocaleString("en-IN")} {t("मत","votes")}</b>}</span></Link>
                <span aria-hidden="true">↗</span></div>)}
            </>}
            {(profile || chosen.length>=2) && <div className="my-5 overflow-x-auto" tabIndex={0}>
              <table className="w-full text-left text-sm">
                <caption className="mb-3 text-left font-bold">{profile ? t("प्रत्याशी परिचय","Candidate profile") : t("तुलना","Comparison")}</caption>
                <thead><tr><th>{t("नाम","Name")}</th>{chosen.map(c=><th key={c.id} className="min-w-36 p-2">{c.name}</th>)}</tr></thead>
                <tbody>{[t("दल","Party"),t("निर्वाचन क्षेत्र","Constituency"),t("चुनाव वर्ष","Election year"),t("मत","Votes"),t("शिक्षा","Education"),t("पेशा","Occupation"),t("संपत्ति","Assets"),t("देनदारियाँ","Liabilities"),t("लंबित मामले","Pending cases"),t("दोषसिद्धि","Convictions"),t("शपथपत्र","Affidavit"),t("घोषणापत्र","Manifesto")].map((label,i)=>
                  <tr key={label} className="odd:bg-slate-50"><th className="min-w-28 p-2 font-medium">{label}</th>
                    {chosen.map(c=><td className="p-2" key={c.id}>{[c.party,c.assembly_name || c.parliament.name,c.year,c.votes?.toLocaleString("en-IN")][i] ?? unknown}</td>)}</tr>)}</tbody>
              </table>
              <p className="mt-3 text-xs text-slate-600">{t("जानकारी न होने का अर्थ शून्य नहीं है। लंबित मामला दोषसिद्धि नहीं है।","Missing values do not mean zero. A pending case does not establish guilt.")}</p>
            </div>}
            <div className="mt-5 flex flex-wrap gap-3 text-xs text-slate-600">
              <a className={action} href={first.source_url}>{assembly ? t("चुनाव परिणाम","ECI results") : t("व्यय रजिस्टर","Expenditure register")} ↗</a>
              {first.source_updated && <span>{t("स्रोत अपडेट","Source updated")} {date(first.source_updated)}</span>}
              <span>{t("रिकॉर्ड लिया गया","Captured")} {date(first.captured_at)}</span>
            </div>
            {profile && <Link className={"mt-5 block "+action} href={profile.assembly_code ? root+"/seat/"+profile.assembly_code : root}>{t("प्रत्याशियों की तुलना करें","Compare candidates")} →</Link>}
          </section>;
        })}
      </div>
      <aside className={box}>
        <h2 className={heading}>{t("मतदाता सेवाएँ","Voter services")}</h2>
        <p className="my-2 text-sm text-slate-600">{t("भारत निर्वाचन आयोग के लिंक","Election Commission of India links")}</p>
        {services.map(([label,url])=><a key={url} href={url} className="flex justify-between gap-3 border-b border-slate-100 py-4 text-sm font-semibold text-emerald-800 hover:underline">{label} <span>↗</span></a>)}
        <details className="mt-5 text-sm"><summary className="cursor-pointer font-bold">{t("मेरा मतदान केंद्र कहाँ है?","Where is my polling station?")}</summary>
          <p className="mt-2">{t("ऊपर मतदाता सूची का लिंक खोलें। अपनी जानकारी केवल आयोग की वेबसाइट पर भरें।","Open the electoral roll link above. Enter your personal details only on the ECI site.")}</p></details>
      </aside>
    </div>
  </div>;
}
