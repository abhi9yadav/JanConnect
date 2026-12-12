import React, {useState} from "react";
import {FlatList, Pressable, StyleSheet, Text, TextInput, View} from "react-native";
import {Stack, useRouter} from "expo-router";
import {Ionicons} from "@expo/vector-icons";
import {useQuery} from "@tanstack/react-query";
import {useAppContext} from "../../src/context/AppContext";
import {apiGet} from "../../src/lib/api";
import {Seat, searchSeats} from "../../src/lib/elections";
import {COLORS as c} from "../../src/lib/theme";
import {EmptyView, LoadingView} from "../../src/components/EmptyState";

export default function Assemblies() {
  const {lang, setLang, t, apiBaseUrl, isFollowed} = useAppContext();
  const hi = lang === "hi";
  const router = useRouter();
  const [district, select] = useState("");
  const [text, search] = useState("");
  const q = useQuery({queryKey:["assembly-index",apiBaseUrl], queryFn:()=>apiGet<Seat[]>("/assembly-index")});
  const seats = q.data || [];
  const districts = [...new Map(seats.map(s=>[s.district_key,s])).values()]
    .sort((a,b)=>a.district_name.localeCompare(b.district_name));
  const area = (s: Seat) => hi && s.district_hi || s.district_name;
  const selected = districts.find(s=>s.district_key===district);
  const listing = !!district || !!text.trim();
  const matches = searchSeats(seats,district,text);
  const change = (key:string) => { select(key); search(""); };
  const open = (s:Seat) => router.push({pathname:"/assemblies/[code]",params:{code:s.code,district:s.district_key}});
  return <View style={{flex:1}}>
    <Stack.Screen options={{title:hi?"उत्तर प्रदेश विधानसभा":"UP Assembly",headerRight:()=>(
      <Pressable hitSlop={10} onPress={()=>setLang(hi?"en":"hi")}><Text style={{color:"white"}}>{t.langSwitch}</Text></Pressable>
    )}}/>
    <View style={{padding:16,gap:12}}>
      <View style={styles.row}>
        <Text style={styles.heading}>{selected ? area(selected) : hi?"अपना ज़िला चुनें":"Choose your district"}</Text>
        {district ? <Pressable onPress={()=>change("")}><Text style={styles.link}>{hi?"सभी ज़िले":"All districts"}</Text></Pressable>:null}
      </View>
      <TextInput value={text} onChangeText={search} autoCorrect={false} clearButtonMode="while-editing"
        placeholderTextColor={c.textMuted} style={styles.input}
        placeholder={hi?"ज़िला, सीट या विधानसभा संख्या":"District, seat or assembly number"}/>
      {q.data && <Text style={{color:c.textMuted}}>{listing ? matches.length : districts.length + (hi?" ज़िले   ·   ":" districts   ·   ") + seats.length} {hi?"विधानसभा सीटें":"assembly seats"}</Text>}
    </View>
    {q.isLoading ? <LoadingView label={t.loading}/> : q.isError ?
      <EmptyView title={hi?"सूची लोड नहीं हुई":"Directory unavailable"} actionLabel={hi?"फिर कोशिश करें":"Retry"} onAction={()=>void q.refetch()}/> :
      <FlatList key={district+"-"+listing} data={listing?matches:districts}
        keyboardShouldPersistTaps="handled" contentContainerStyle={{paddingHorizontal:16,paddingBottom:40,gap:8}}
        refreshing={q.isRefetching} onRefresh={()=>void q.refetch()}
        keyExtractor={s=>s.district_key+s.id}
        ListEmptyComponent={<EmptyView title={hi?"कोई सीट नहीं मिली":"No matching seats"} actionLabel={hi?"साफ़ करें":"Reset"} onAction={()=>change("")}/>}
        renderItem={({item:s})=><Pressable style={[styles.row,styles.card]} accessibilityRole="button"
          onPress={()=>listing?open(s):change(s.district_key)}>
          {listing && <Text style={styles.number}>{s.code}</Text>}
          <View style={{flex:1,gap:3}}>
            <Text style={styles.title}>{listing ? hi && s.name_hi || s.name : area(s)}</Text>
            <Text style={{color:c.textMuted}}>{listing ? area(s) :
              seats.filter(x=>x.district_key===s.district_key).length + (hi?" सीटें":" seats")}</Text>
          </View>
          {listing && isFollowed(s.id) && <Ionicons name="star" color={c.amber} size={17}/>}
          <Ionicons name="chevron-forward" color={c.textMuted} size={18}/>
        </Pressable>}/>}
  </View>;
}
const styles=StyleSheet.create({
  heading:{fontSize:23,color:c.navy,fontWeight:"800",flex:1},
  title:{fontSize:17,fontWeight:"700",color:c.navy},
  row:{flexDirection:"row",alignItems:"center",gap:12},
  link:{color:c.emerald,fontWeight:"700",paddingVertical:10},
  number:{color:c.emerald,fontWeight:"800",backgroundColor:c.emeraldSoft,padding:10,borderRadius:10},
  card:{backgroundColor:"white",padding:14,borderRadius:14,borderWidth:1,borderColor:c.border},
  input:{fontSize:16,color:c.text,backgroundColor:"white",padding:14,borderWidth:1,borderColor:c.border,borderRadius:12},
});
