import React, {useState} from "react";
import {Alert, FlatList, Image, Pressable, StyleSheet, Text, View} from "react-native";
import {Stack, useLocalSearchParams, useRouter} from "expo-router";
import {useQuery, useQueryClient} from "@tanstack/react-query";
import * as Picker from "expo-image-picker";
import {useAppContext} from "../../src/context/AppContext";
import {apiGet, apiPost, apiRequest} from "../../src/lib/api";
import {COLORS as c} from "../../src/lib/theme";
import {EmptyView,LoadingView} from "../../src/components/EmptyState";

type Photo={id:string;stage:string;status:string};
type Issue={id:string;title:string;entity_id?:string;description:string;observation_date?:string;
  supports?:number;review_status?:string;citizen_progress?:string;photos?:Photo[];
  timeline?:{at:string;status:string}[]};
const labels:Record<string,string>={
  PENDING:"समीक्षा बाकी",PUBLISH:"प्रकाशित",PUBLISHED:"प्रकाशित",REJECT:"अस्वीकृत",REJECTED:"अस्वीकृत",
  DISPUTE:"विवादित",DISPUTED:"विवादित",STILL_OPEN:"समस्या जारी",IMPROVING:"सुधार हो रहा है",RESOLVED:"हल हुआ",
  BEFORE:"पहले",AFTER:"बाद में",APPROVED:"स्वीकृत",UPLOADED:"अपलोड हुआ"
};
function status(value:string,hi:boolean){
  if(hi && labels[value])return labels[value];
  return value.split("_").map(v=>hi?labels[v]||v:v.toLowerCase()).join(" ");
}
function Action({text,run,active=false}:{text:string;run:()=>void;active?:boolean}){
  return <Pressable accessibilityRole="button" onPress={run} style={[s.btn,active&&{backgroundColor:c.navy}]}>
    <Text style={{color:active?"white":c.emerald,fontWeight:"700"}}>{text}</Text>
  </Pressable>;
}

export default function Issues(){
  const {area,name,mine,report}=useLocalSearchParams<{area?:string;name?:string;mine?:string;report?:string}>();
  const {authToken,apiBaseUrl,lang,t}=useAppContext();
  const router=useRouter();
  const hi=lang==="hi";
  const [tab,setTab]=useState(mine||!area?"mine":"trending");
  const personal=tab==="mine";
  const qs=area?"?entity_id="+encodeURIComponent(area):"";
  const path=personal?"/citizen-reports/mine":tab==="trending"?"/issues/trending":"/citizen-reports";
  const query=useQuery({queryKey:["issues",apiBaseUrl,path,area,personal?authToken:"public"],
    queryFn:()=>apiGet<Issue[]>(path+qs,authToken),enabled:!personal||!!authToken,refetchInterval:30000});
  const account=useQuery({queryKey:["roles",apiBaseUrl,authToken],enabled:!!authToken,
    queryFn:()=>apiGet<{roles:string[]}>("/auth/me",authToken)});
  const moderator=authToken&&account.data?.roles.some(role=>["COMMUNITY_MODERATOR","SUPER_ADMIN","DISTRICT_ADMIN","DATA_REVIEWER"].includes(role));
  const rows=query.data||[];
  return <>
    <Stack.Screen options={{title:hi?"नागरिक समस्याएँ":"Civic issues"}}/>
    <FlatList contentContainerStyle={{padding:14,gap:12,paddingBottom:48}} keyExtractor={r=>tab+r.id}
      data={report?[...rows].sort((a,b)=>Number(b.id===report)-Number(a.id===report)):rows}
      refreshing={query.isRefetching} onRefresh={()=>{if(!personal||authToken)void query.refetch()}}
      ListHeaderComponent={<View style={{gap:12}}>
        <View style={[s.card,{backgroundColor:c.navy}]}>
          <Text style={{color:c.emeraldBorder,fontWeight:"700"}}>{hi?"नागरिकों की रिपोर्ट · सरकारी स्थिति नहीं":"CITIZEN REPORTS · UNOFFICIAL"}</Text>
          <Text style={{color:"white",fontSize:23,fontWeight:"800"}}>{name||(hi?"मेरी शिकायतें":"My reports")}</Text>
          <View style={s.row}>
            <Action text={"+ "+t.reportIssue} run={()=>router.push({pathname:"/report",params:{area:area||"",name:name||""}})}/>
            {!!moderator && <Action text={hi?"समीक्षा":"Review queue"} run={()=>router.push("/issues/review")}/>}
            <Action text={t.alerts} run={()=>router.push("/notifications")}/>
          </View>
        </View>
        {area && <View style={s.row}>
          <Action active={tab==="trending"} text={hi?"चर्चित":"Trending"} run={()=>setTab("trending")}/>
          <Action active={tab==="recent"} text={hi?"हाल की":"Recent"} run={()=>setTab("recent")}/>
          <Action active={personal} text={hi?"मेरी":"Mine"} run={()=>setTab("mine")}/>
        </View>}
        {tab==="trending" && <Text style={s.muted}>{hi?"पिछले 7 दिन की नई और समर्थित समस्याएँ, समर्थन के क्रम में।":"New or supported in the past 7 days, ordered by recent support."}</Text>}
      </View>}
      renderItem={({item})=><IssueCard issue={item} mine={personal}/>}
      ListEmptyComponent={personal&&!authToken?<EmptyView title={t.signInRequired} actionLabel={t.tabProfile} onAction={()=>router.push("/(tabs)/profile")}/>:
        query.isLoading?<LoadingView label={t.loading}/>:query.isError?
        <EmptyView title={hi?"लोड नहीं हुआ":"Could not load issues"} actionLabel={hi?"फिर कोशिश करें":"Retry"} onAction={()=>void query.refetch()}/>:
        <EmptyView title={hi?"अभी कोई रिपोर्ट नहीं":"No reports yet"}/>}/>
  </>;
}

function IssueCard({issue:r,mine}:{issue:Issue;mine:boolean}){
  const {lang,apiBaseUrl,authToken,t}=useAppContext();
  const hi=lang==="hi";
  const qc=useQueryClient();
  const [busy,setBusy]=useState(false);
  const [show,setShow]=useState(false);
  const photos=useQuery({queryKey:["gallery",apiBaseUrl,r.id],queryFn:()=>apiGet<Photo[]>("/issues/"+r.id+"/photos"),enabled:show});
  async function mutate(work:()=>Promise<unknown>){
    if(!authToken)return Alert.alert(t.signInRequired);
    if(busy)return;
    setBusy(true);
    try{await work();await qc.invalidateQueries({queryKey:["issues"]});}
    catch(e){Alert.alert(t.brand,(e as Error).message)}
    finally{setBusy(false)}
  }
  async function add(stage:string){
    const picked=await Picker.launchImageLibraryAsync({mediaTypes:["images"],quality:0.75});
    if(picked.canceled)return;
    const asset=picked.assets[0];
    const data=new FormData();
    data.append("photo",{uri:asset.uri,name:"photo.jpg",type:asset.mimeType||"image/jpeg"} as unknown as Blob);
    await apiRequest("/issues/"+r.id+"/photos?stage="+stage,{method:"POST",formData:data,token:authToken});
    Alert.alert(hi?"फ़ोटो समीक्षा के लिए भेजी गई":"Photo submitted for review");
  }
  return <View style={s.card}>
    <Text style={s.heading}>{r.title}</Text>
    <Text style={s.muted}>{r.description}</Text>
    {r.observation_date && <Text style={s.muted}>{r.observation_date} {r.citizen_progress && " · "+status(r.citizen_progress,hi)}</Text>}
    {mine ? <>
      <Text style={s.tag}>{hi?"शिकायत का इतिहास":"Report timeline"} · IST</Text>
      {r.timeline?.map((ev,i)=><View key={i} style={s.event}>
        <Text style={s.tag}>{status(ev.status,hi)}</Text>
        <Text style={s.muted}>{new Date(ev.at).toLocaleString(hi?"hi-IN":"en-IN",{timeZone:"Asia/Kolkata"})}</Text>
      </View>)}
      {r.review_status==="PUBLISHED" && <>
        <Text style={s.muted}>{hi?"अपने अनुभव के अनुसार अपडेट करें":"Update your observation"}</Text>
        <View style={s.row}>{["STILL_OPEN","IMPROVING","RESOLVED"].map(v=>
          <Action key={v} text={status(v,hi)} run={()=>void mutate(()=>apiPost("/citizen-reports/"+r.id+"/progress?status="+v,{},authToken))}/>)}</View>
      </>}
      {["PENDING","PUBLISHED"].includes(r.review_status||"") && <>
        <Text style={s.muted}>{hi?"चेहरे या पहचान पत्र वाली फ़ोटो न भेजें।":"Avoid faces and ID documents. Photos are reviewed."}</Text>
        <View style={s.row}>{["BEFORE","AFTER"].map(stage=>{
          const photo=r.photos?.find(p=>p.stage===stage&&p.status!=="REJECTED");
          return photo?<Text style={s.tag} key={stage}>{status(stage,hi)} · {status(photo.status,hi)}</Text>:
            <Action key={stage} text={"+ "+status(stage,hi)+(hi?" फ़ोटो":" photo")} run={()=>void mutate(()=>add(stage))}/>
        })}</View>
      </>}
    </>:<View style={s.row}>
      <Action text={(hi?"समर्थन जोड़ें / हटाएँ":"Toggle support")+(r.supports!=null?" · "+r.supports:"")}
        run={()=>void mutate(async()=>{
          const res=await apiPost<{supported:boolean}>("/issues/"+r.id+"/support",{},authToken);
          Alert.alert(res.supported?(hi?"समर्थन जोड़ा":"Support added"):(hi?"समर्थन हटाया":"Support removed"));
        })}/>
    </View>}
    {busy && <Text style={s.muted}>{t.loading}</Text>}
    {(!mine||r.review_status==="PUBLISHED") && <Action text={show?(hi?"फ़ोटो छुपाएँ":"Hide photos"):(hi?"पहले और बाद की फ़ोटो":"Before & after photos")} run={()=>setShow(!show)}/>}
    {show && (photos.isLoading?<Text>{t.loading}</Text>:photos.isError?<Text>{t.notAvailable}</Text>:<View style={s.row}>
      {["BEFORE","AFTER"].map(stage=>{
        const photo=photos.data?.find(p=>p.stage===stage);
        return <View key={stage} style={{flex:1,gap:6}}>
          <Text style={s.tag}>{status(stage,hi)}</Text>
          {photo?<Image accessibilityLabel={status(stage,hi)} source={{uri:apiBaseUrl+"/issue-photos/"+photo.id}} resizeMode="contain"
            style={{width:"100%",height:164,borderRadius:10,backgroundColor:c.bg}}/>:<Text>{t.notAvailable}</Text>}
        </View>
      })}
    </View>)}
  </View>
}
const s=StyleSheet.create({
  card:{padding:16,gap:12,borderWidth:1,borderColor:c.border,backgroundColor:"white",borderRadius:16},
  row:{flexDirection:"row",gap:8,flexWrap:"wrap",alignItems:"center"},
  btn:{backgroundColor:c.emeraldSoft,padding:12,minHeight:44,borderRadius:10,justifyContent:"center"},
  heading:{color:c.navy,fontSize:18,fontWeight:"800"},
  muted:{color:c.textMuted,fontSize:14,lineHeight:21},
  event:{borderLeftWidth:3,borderColor:c.emerald,paddingLeft:12,gap:4},
  tag:{color:c.navy,fontWeight:"700",textTransform:"capitalize"}
});
