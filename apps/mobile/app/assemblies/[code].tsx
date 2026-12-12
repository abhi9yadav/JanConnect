import React, {useState} from "react";
import {Alert, Linking, Pressable, RefreshControl, ScrollView, Share, StyleSheet, Text, View} from "react-native";
import {Stack, useLocalSearchParams, useRouter} from "expo-router";
import {useQuery} from "@tanstack/react-query";
import {Ionicons} from "@expo/vector-icons";
import {useAppContext} from "../../src/context/AppContext";
import {EmptyView, LoadingView} from "../../src/components/EmptyState";
import {apiGet} from "../../src/lib/api";
import {ballots, Candidate, Directory, shareCard, toggle} from "../../src/lib/elections";
import {COLORS as c} from "../../src/lib/theme";

function Button({title, onPress, active=false, disabled=false}:{
  title:string; onPress:()=>void; active?:boolean; disabled?:boolean;
}) {
  return <Pressable accessibilityRole="button" disabled={disabled} accessibilityState={{disabled}}
    onPress={onPress} style={[s.button,active && {backgroundColor:c.emerald},disabled && {opacity:0.5}]}>
    <Text style={{fontWeight:"700",color:active?"white":c.emerald}}>{title}</Text>
  </Pressable>;
}

function Source({url,title}:{url:string;title:string}) {
  const {lang}=useAppContext();
  if (!/^https:\/\/[a-z0-9.-]+\//i.test(url)) return null;
  return <Pressable accessibilityRole="link" style={{paddingVertical:8}}
    onPress={()=>Linking.openURL(url).catch(()=>Alert.alert(lang==="hi"?"लिंक नहीं खुला":"Could not open link"))}>
    <Text style={s.link}>{title}  ↗</Text>
  </Pressable>;
}

export default function Assembly() {
  const {district,code}=useLocalSearchParams<{district:string;code:string}>();
  const {lang,t,apiBaseUrl,isFollowed,followArea,unfollowArea}=useAppContext();
  const hi=lang==="hi";
  const router=useRouter();
  const q=useQuery({queryKey:["assembly-results",apiBaseUrl,district],
    queryFn:()=>apiGet<Directory>("/elections?district="+encodeURIComponent(district)),
    enabled:!!district});
  const seat=q.data?.items.find(x=>x.code===code);
  const [index,setIndex]=useState(0);
  const groups=ballots(q.data?.candidates||[],code);
  const records=groups[index]||groups[0];
  const title=seat ? hi && seat.name_hi || seat.name : hi?"विधानसभा":"Assembly";
  const member=q.data?.members?.[code];
  async function send(whatsapp:boolean) {
    if (!seat) return;
    const message=shareCard(seat,hi,process.env.EXPO_PUBLIC_SITE_URL);
    try {
      if (whatsapp) await Linking.openURL("https://wa.me/?text="+encodeURIComponent(message));
      else await Share.share({message});
    } catch { Alert.alert(hi?"शेयर नहीं हो सका":"Unable to share"); }
  }
  return <>
    <Stack.Screen options={{title}}/>
    {q.isLoading ? <LoadingView label={t.loading}/> : !seat ?
      <EmptyView title={hi?"सीट उपलब्ध नहीं है":"Seat unavailable"} actionLabel={hi?"फिर कोशिश करें":"Retry"} onAction={()=>void q.refetch()}/> :
      <ScrollView contentContainerStyle={{padding:14,gap:14,paddingBottom:50}}
        refreshControl={<RefreshControl refreshing={q.isRefetching} onRefresh={()=>void q.refetch()}/>}>
        <View style={[s.card,{backgroundColor:c.navy,padding:19}]}>
          <Text style={{color:c.emeraldBorder,fontWeight:"700"}}>{hi?"विधानसभा":"ASSEMBLY"}  {seat.code}   ·   {hi && seat.district_hi || seat.district_name}</Text>
          <Text style={{fontSize:28,fontWeight:"800",color:"white"}}>{title}</Text>
          <Text style={{color:"white"}}>{hi?"लोकसभा":"Lok Sabha"}  {seat.parliament.code} · {seat.parliament.name}</Text>
          <View style={s.row}>
            <Button active title={isFollowed(seat.id)?t.following:t.followArea}
              onPress={()=>isFollowed(seat.id)?unfollowArea(seat.id):followArea({id:seat.id,name_en:seat.name,name_hi:seat.name_hi,entity_type:"ASSEMBLY_CONSTITUENCY"})}/>
            <Button title="WhatsApp" onPress={()=>void send(true)}/>
            <Button title={hi?"शेयर":"Share"} onPress={()=>void send(false)}/>
          </View>
        </View>
        <View style={s.row}>
          <Button active title={hi?"स्थानीय समस्याएँ":"Local issues"} onPress={()=>router.push({pathname:"/issues",params:{area:seat.id,name:title}})}/>
          <Button title={hi?"स्थानीय जानकारी":"Civic dashboard"} onPress={()=>router.push("/area/"+seat.id)}/>
          {seat.community_id && <Button title={t.tabChaupal} onPress={()=>router.push("/community/"+seat.community_id)}/>}
          <Button title={t.schemes} onPress={()=>router.push("/schemes")}/>
        </View>
        <View style={s.card}>
          <Text style={s.h}>{hi?"विधायक का रिकॉर्ड":"MLA record"}</Text>
          {member ? <>
            <Text style={s.name}>{member.name} · {member.party || t.notAvailable}</Text>
            <Source url={member.source_url} title={(hi?"स्रोत · ":"Source · ")+member.as_of}/>
          </> : <Text style={s.muted}>{hi?"इस सीट के वर्तमान विधायक का सत्यापित रिकॉर्ड उपलब्ध नहीं है।":"No verified current MLA record for this seat."}</Text>}
          <Source url={"https://upvidhansabhaproceedings.gov.in/"+lang+"/member-s-information"}
            title={hi?"विधानसभा में सदस्य खोजें":"Check the Assembly member directory"}/>
        </View>
        {groups.length>1 && <View style={s.row}>{groups.map((g,i)=>
          <Button key={g[0].register_id+g[0].year} title={String(g[0].year)} active={records===g} onPress={()=>setIndex(i)}/>)}</View>}
        {records ? <Results key={seat.id+records[0].register_id+records[0].year} rows={records}/> :
          <EmptyView title={hi?"परिणाम उपलब्ध नहीं हैं":"Results unavailable"}/>}
        <View style={s.card}>
          <Source url={seat.source.url} title={hi?"विधानसभा स्रोत":"Assembly source"}/>
          <Source url={seat.mapping_url} title={hi?"लोकसभा मानचित्रण":"Parliamentary mapping"}/>
          <Text style={s.muted}>{t.disclaimerShort}</Text>
        </View>
      </ScrollView>}
  </>;
}

function Results({rows}:{rows:Candidate[]}) {
  const {lang,t}=useAppContext();
  const hi=lang==="hi";
  const [ids,setIds]=useState<string[]>([]);
  const [focus,setFocus]=useState("");
  const [comparing,compare]=useState(false);
  const chosen=rows.filter(r=>ids.includes(r.id));
  const maximum=Math.max(1,...rows.map(r=>r.votes??0));
  const votes=(r:Candidate)=>r.votes?.toLocaleString("en-IN")??t.notAvailable;
  const money=(v?:string|null)=>v==null?t.notAvailable:"₹"+v;
  return <View style={s.card}>
    <Text style={s.h}>{rows[0].year}  ·  {hi?"विधानसभा परिणाम":"Assembly results"}</Text>
    <Text style={s.muted}>{hi?"पुराने चुनाव के मत। ये वर्तमान उम्मीदवारों की सूची नहीं है।":"Historical votes. Current nominations may differ."}</Text>
    {comparing ? <>
      <Button title={hi?"← सभी उम्मीदवार":"← All candidates"} onPress={()=>compare(false)}/>
      <ScrollView horizontal contentContainerStyle={{gap:8}} showsHorizontalScrollIndicator>
        {chosen.map(r=><View key={r.id} style={{width:164,backgroundColor:c.bg,borderRadius:12,padding:12,gap:10}}>
          <Text style={[s.name,{minHeight:62}]}>{r.name}</Text>
          <Text style={s.muted}>{hi?"दल":"Party"}</Text><Text style={s.name}>{r.party||t.notAvailable}</Text>
          <Text style={s.muted}>{hi?"मत":"Votes"}</Text><Text style={s.name}>{votes(r)}</Text>
          <Details row={r}/>
        </View>)}
      </ScrollView>
    </> : <>
      <Text style={s.muted}>{hi?"नाम दबाकर विवरण देखें। तुलना के लिए 2 या 3 चुनें।":"Tap a name for details. Select 2 or 3 to compare."}</Text>
      <Button active disabled={chosen.length<2} title={(hi?"तुलना करें":"Compare")+"  ("+chosen.length+"/3)"} onPress={()=>compare(true)}/>
      {rows.map(r=><View key={r.id} style={s.line}>
        <View style={{flexDirection:"row",alignItems:"center",gap:6}}>
          <Pressable accessibilityRole="checkbox" accessibilityLabel={r.name}
            accessibilityState={{checked:ids.includes(r.id),disabled:ids.length===3&&!ids.includes(r.id)}}
            disabled={ids.length===3&&!ids.includes(r.id)} onPress={()=>setIds(toggle(ids,r.id))} style={{padding:9}}>
            <Ionicons name={ids.includes(r.id)?"checkbox":"square-outline"} size={24} color={ids.includes(r.id)?c.emerald:c.textSubtle}/>
          </Pressable>
          <Pressable accessibilityRole="button" accessibilityState={{expanded:focus===r.id}}
            onPress={()=>setFocus(focus===r.id?"":r.id)} style={{flex:1,gap:5}}>
            <Text style={s.name}>{r.name} {focus===r.id?"−":"+"}</Text>
            <View style={[s.row,{justifyContent:"space-between"}]}>
              <Text style={s.muted}>{r.party||t.notAvailable}</Text>
              <Text style={s.link}>{votes(r)} {hi?"मत":"votes"}</Text>
            </View>
            <View style={{height:8,backgroundColor:c.border,borderRadius:5}}>
              <View style={{height:8,borderRadius:5,backgroundColor:c.emerald,width:((r.votes??0)/maximum*100)+"%" as `${number}%`}}/>
            </View>
          </Pressable>
        </View>
        {focus===r.id && <Details row={r}/>}
      </View>)}
      {chosen.length>=2 && <Button active title={hi?"तुलना करें":"Compare selected"} onPress={()=>compare(true)}/>}
    </>}
    <Source url={rows[0].source_url} title={hi?"परिणाम का स्रोत":"Election result source"}/>
    <Source url="https://www.eci.gov.in/affidavitt-portal" title={hi?"चुनाव आयोग के शपथपत्र":"ECI candidate affidavits"}/>
    <Text style={s.muted}>{hi?"दर्ज मामले दोषसिद्धि नहीं हैं।":"Declared cases do not establish guilt."}</Text>
  </View>;

  function Details({row}:{row:Candidate}) {
    const a=row.affidavit;
    return <View style={{gap:10,paddingVertical:8}}>
      {[[hi?"शिक्षा":"Education",a?.education??t.notAvailable],
        [hi?"संपत्ति":"Assets",money(a?.assets)],
        [hi?"देनदारियाँ":"Liabilities",money(a?.liabilities)],
        [hi?"घोषित आपराधिक मामले":"Declared criminal cases",a?.cases??t.notAvailable]
      ].map(([label,value])=><View key={label}><Text style={s.muted}>{label}</Text><Text style={s.name}>{value}</Text></View>)}
      {a && <Source url={a.source_url} title={(hi?"शपथपत्र · ":"Affidavit · ")+a.as_of}/>}
    </View>;
  }
}
const s=StyleSheet.create({
  card:{padding:16,gap:10,borderRadius:16,borderColor:c.border,borderWidth:1,backgroundColor:"white"},
  row:{flexDirection:"row",flexWrap:"wrap",alignItems:"center",gap:8},
  h:{fontSize:19,fontWeight:"800",color:c.navy},
  name:{fontSize:16,fontWeight:"700",color:c.navy},
  muted:{fontSize:14,color:c.textMuted,lineHeight:21},
  button:{minHeight:44,paddingHorizontal:12,paddingVertical:9,borderRadius:10,justifyContent:"center",backgroundColor:c.emeraldSoft,borderWidth:1,borderColor:c.emeraldBorder},
  link:{color:c.emerald,fontWeight:"700"},
  line:{borderTopWidth:1,borderColor:c.border,paddingVertical:10},
});
