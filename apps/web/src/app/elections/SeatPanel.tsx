"use client";

import Link from "next/link";
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { useAppContext } from "@/components/Providers";
import { API_BASE, publicGet } from "@/lib/api";
import type { Seat } from "./ElectionDesk";

type Post = {id:string; title:string; body:string; comments_count:number};
type Issue = {id:string; title:string; description:string; review_status:string; citizen_progress?:string;
  timeline?:Array<{status:string;at:string}>};
type Scheme = {id:string; name:string; name_hi:string|null; category:string};
type Answer = {answer:string; citations:{title:string;source_url:string|null}[]};
const control = "w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm";
const button = "rounded-lg bg-emerald-800 px-4 py-2 text-sm font-semibold text-white disabled:opacity-50";
const link = "font-semibold text-emerald-800 underline underline-offset-4";

export default function SeatPanel({seat}:{seat:Seat}) {
  const {lang,authToken,userEmail} = useAppContext();
  const t = (hi:string,en:string)=> lang==="hi"?hi:en;
  const [tab,setTab]=useState(0);
  const [busy,setBusy]=useState(false);
  const [message,setMessage]=useState("");
  const [answer,setAnswer]=useState<Answer>();
  const [question,setQuestion]=useState("");
  const [filter,setFilter]=useState("");
  const community="/communities/"+seat.community_id;
  const feed=useQuery({queryKey:["seat-feed",seat.id],enabled:!!seat.community_id && tab===0,
    queryFn:()=>publicGet<Post[]>(community+"/posts?limit=4")});
  const issues=useQuery({queryKey:["seat-issues",seat.id],enabled:tab===1,
    queryFn:()=>publicGet<Issue[]>("/citizen-reports?entity_id="+seat.id)});
  const mine=useQuery({queryKey:["my-reports",seat.id,userEmail],enabled:tab===1 && !!authToken,
    gcTime:0, staleTime:0, retry:false,queryFn:async()=>{
      const r=await fetch(API_BASE+"/citizen-reports/mine?entity_id="+seat.id,
        {headers:{Authorization:"Bearer "+authToken},cache:"no-store"});
      if(!r.ok)throw new Error();
      return r.json() as Promise<Issue[]>;
    }});
  const schemes=useQuery({queryKey:["national-schemes"],enabled:tab===3,
    queryFn:()=>publicGet<Scheme[]>("/schemes?limit=100")});
  const login=<Link className={link} href="/profile">{t("भाग लेने के लिए साइन इन करें","Sign in to participate")} →</Link>;
  const labels:Record<string,string>={PENDING:"समीक्षा में",PUBLISHED:"प्रकाशित",PUBLISH:"प्रकाशित",
    REJECT:"अस्वीकृत",REJECTED:"अस्वीकृत",DISPUTED:"विवादित",DISPUTE:"विवादित",
    STILL_OPEN:"समस्या बाकी है",IMPROVING:"सुधार हुआ",RESOLVED:"समस्या हल हुई"};
  const status=(key:string)=>t(labels[key]||key,key.replaceAll("_"," "));
  const failure=t("डेटा लोड नहीं हो पाया। फिर प्रयास करें।","Could not load records. Please retry.");
  async function send(path:string,body:FormData|object,form?:HTMLFormElement) {
    if(busy)return;
    setBusy(true);setMessage("");
    const ai=path==="/ai/ask";
    if(ai)setAnswer(undefined);
    try {
      const headers:Record<string,string>={};
      if(!ai)headers.Authorization="Bearer "+authToken;
      if(!(body instanceof FormData))headers["Content-Type"]="application/json";
      const r=await fetch(API_BASE+path,{method:"POST",headers,body:body instanceof FormData?body:JSON.stringify(body)});
      if(!r.ok){
        setMessage(r.status===401?t("फिर लॉग इन करें","Please sign in again"):r.status===409?
          t("डुप्लिकेट या अमान्य अपडेट","Duplicate or invalid update"):t("जानकारी जाँचें और फिर प्रयास करें।","Check your entries and try again."));
        return;
      }
      const result=await r.json();
      if(ai){setAnswer(result);return;}
      form?.reset();
      setMessage(path.endsWith("/polls")?t("सर्वे चौपाल में प्रकाशित हुआ।","Poll posted in the community."):
        t("रिपोर्ट अपडेट हुई।","Report saved."));
      if(tab===1) await Promise.all([mine.refetch(),issues.refetch()]);
    } catch { setMessage(failure); } finally {setBusy(false);}
  }
  const shown=(schemes.data||[]).filter(s=>[s.name,s.name_hi||"",s.category].some(x=>x.toLowerCase().includes(filter.trim().toLowerCase())));
  return <section className="min-w-0 space-y-4 rounded-2xl border border-slate-200 bg-white p-5 text-sm sm:p-6">
    <div className="flex flex-wrap gap-2">
      {[t("चौपाल","Community"),t("समस्याएँ","Issue tracker"),"JanAI",t("योजनाएँ","Schemes")].map((label,i)=>
        <button key={i} disabled={busy} aria-pressed={tab===i} onClick={()=>{setTab(i);setMessage("")}}
          className={"rounded-lg px-3 py-2 font-semibold "+(tab===i?"bg-[#102f45] text-white":"bg-slate-100 hover:bg-emerald-50")}>{label}</button>)}
    </div>
    {message && <p role="status" className="rounded-lg bg-amber-50 p-3">{message}</p>}
    {tab===0 && (seat.community_id ? <>
      <div className="flex flex-wrap justify-between gap-2"><h2 className="text-lg font-bold">{t("स्थानीय चर्चा","Local discussions")}</h2>
        <Link className={link} href={"/community/"+seat.community_id}>{t("पोस्ट, जवाब और सर्वे","Posts, replies & polls")} →</Link></div>
      {feed.isLoading && <p>…</p>}{feed.isError && <p>{failure}</p>}
      {feed.data?.length===0 && <p>{t("चौपाल में पहली स्थानीय चर्चा शुरू करें।","Start the first local discussion in this community.")}</p>}
      {feed.data?.map(p=><Link key={p.id} className="block border-t border-slate-100 pt-3" href={"/community/"+seat.community_id}>
        <strong>{p.title}</strong><p className="line-clamp-2 break-words">{p.body}</p><small>{p.comments_count} {t("जवाब","replies")}</small></Link>)}
      {authToken ? <details><summary className="cursor-pointer font-semibold">{t("स्थानीय सर्वे बनाएँ","Create a civic poll")}</summary>
        <form className="mt-3 space-y-2" onSubmit={e=>{e.preventDefault();const f=new FormData(e.currentTarget);
          send(community+"/polls",{question:f.get("question"),options:f.getAll("choice")},e.currentTarget)}}>
          <input required minLength={5} maxLength={400} className={control} name="question" placeholder={t("स्थानीय मुद्दे पर सवाल","Question about a local issue")}/>
          {[1,2].map(i=><input key={i} required maxLength={150} name="choice" className={control} placeholder={t("विकल्प ","Option ")+i}/>)}
          <button className={button} disabled={busy}>{t("सर्वे प्रकाशित करें","Publish poll")}</button>
        </form></details>:login}
    </>:<p>{t("चौपाल उपलब्ध नहीं है","Community unavailable")}</p>)}
    {tab===1 && <>
      <p className="rounded-lg bg-amber-50 p-3">{t("ये नागरिकों की रिपोर्ट हैं। यह सरकारी शिकायत पोर्टल नहीं है। निजी जानकारी न दें।","Citizen observations only. Official complaints go to the government portal. Omit personal details.")}</p>
      {authToken ? <>
        <form className="space-y-2" onSubmit={e=>{e.preventDefault();const f=new FormData(e.currentTarget);
          f.set("entity_id",seat.id);send("/citizen-reports",f,e.currentTarget)}}>
          <input className={control} required name="title" minLength={4} maxLength={300} placeholder={t("समस्या का शीर्षक","Issue title")}/>
          <textarea className={control} required name="description" minLength={5} maxLength={4000} placeholder={t("क्या हुआ और कहाँ?","What happened and where?")}/>
          <label className="block">{t("देखने की तारीख","Observation date")}<input className={control} required type="date" name="observation_date"/></label>
          <button className={button} disabled={busy}>{t("समीक्षा के लिए भेजें","Submit for review")}</button>
        </form>
        <h3 className="font-bold">{t("मेरी रिपोर्ट","My reports")}</h3>
        {mine.isError && <p>{failure}</p>}
        {mine.data?.map(r=><article key={r.id} className="space-y-2 rounded-lg bg-slate-50 p-3">
          <strong>{r.title}</strong> · {status(r.review_status)}
          {r.timeline?.map((item,i)=><p className="text-xs" key={i}>{status(item.status)} · {new Date(item.at.match(/Z|[+-]\d\d:\d\d$/)?item.at:item.at+"Z").toLocaleString("en-IN",{timeZone:"Asia/Kolkata"})} IST</p>)}
          {r.review_status==="PUBLISHED" && <div className="flex flex-wrap gap-2">{["STILL_OPEN","IMPROVING","RESOLVED"].map(state=>
            <button key={state} disabled={busy} className={link} onClick={()=>send("/citizen-reports/"+r.id+"/progress?status="+state,{})}>{status(state)}</button>)}</div>}
        </article>)}
      </>:login}
      <h3 className="font-bold">{t("प्रकाशित नागरिक रिपोर्ट","Published citizen reports")}</h3>
      {issues.isError && <p>{failure}</p>}
      {issues.data?.length===0 && <p>{t("अभी कोई प्रकाशित रिपोर्ट नहीं है।","No published reports yet.")}</p>}
      {issues.data?.map(r=><article key={r.id} className="border-t pt-2"><strong>{r.title}</strong>
        <p className="break-words">{r.description}</p>{r.citizen_progress && <small>{t("नागरिक के अनुसार","Reported by citizen")} · {status(r.citizen_progress)}</small>}</article>)}
    </>}
    {tab===2 && <>
      <p>{t("स्रोत आधारित खोज। केवल प्रकाशित रिकॉर्ड।","JanAI searches published records and cites its sources.")}</p>
      <div className="flex flex-wrap gap-2">{[t("मेरी लोकसभा कौन सी है?","Which Lok Sabha seat?"),t("सरकारी योजनाएँ","Government schemes"),t("शिकायत कहाँ करें?","Where can I file a complaint?")].map(q=>
        <button key={q} className="rounded-lg bg-emerald-50 p-2" onClick={()=>setQuestion(q)}>{q}</button>)}</div>
      <form className="flex gap-2" onSubmit={e=>{e.preventDefault();send("/ai/ask",{question,area_id:seat.id,language:lang})}}>
        <input className={control} value={question} required minLength={2} maxLength={500} placeholder={t("क्षेत्र के बारे में पूछें","Ask about this area")} onChange={e=>setQuestion(e.target.value)}/>
        <button className={button} disabled={busy}>{t("पूछें","Ask")}</button></form>
      {answer && <div className="space-y-2"><p className="whitespace-pre-line break-words">{answer.answer}</p>
        {answer.citations.map((c,i)=>c.source_url?.startsWith("https://") && <a key={i} className={"block "+link} href={c.source_url}>{c.title} ↗</a>)}</div>}
    </>}
    {tab===3 && <>
      <p>{t("योजना सूची। पात्रता संबंधित विभाग से जाँचें।","Scheme directory. Confirm eligibility with the department.")}</p>
      <input className={control} type="search" value={filter} onChange={e=>setFilter(e.target.value)} placeholder={t("योजना खोजें","Search schemes")}/>
      {schemes.isError && <p>{failure}</p>}{schemes.isSuccess && !shown.length && <p>{t("कोई योजना नहीं मिली","No matching scheme")}</p>}
      {shown.map(s=><Link key={s.id} className={"block "+link} href={"/schemes/"+s.id}>{t(s.name_hi||s.name,s.name)} →</Link>)}
    </>}
  </section>;
}
