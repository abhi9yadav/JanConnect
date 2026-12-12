import React,{useState} from "react";
import {FlatList,Image,Text,View,Alert,Pressable} from "react-native";
import {Stack} from "expo-router";
import {useMutation,useQuery,useQueryClient} from "@tanstack/react-query";
import {apiGet,apiPost} from "../../src/lib/api";
import {useAppContext} from "../../src/context/AppContext";
import {COLORS as c} from "../../src/lib/theme";
import {EmptyView,LoadingView} from "../../src/components/EmptyState";

type Entry={id:string;title?:string;body?:string;reason_category?:string;stage?:string;observation_date?:string;target_type?:string};
const queues=["issues","issue-photos","reports"] as const;
export default function Review(){
  const {authToken,lang,t,apiBaseUrl}=useAppContext();
  const hi=lang==="hi";
  const qc=useQueryClient();
  const [index,setIndex]=useState(0);
  const url="/moderation/"+queues[index];
  const query=useQuery({queryKey:["review",url,authToken,apiBaseUrl],enabled:!!authToken,
    queryFn:()=>apiGet<Entry[]>(url,authToken),retry:false});
  const review=useMutation({
    mutationFn:({id,approve,tab}:{id:string;approve:boolean;tab:number})=>{
      if(tab===0)return apiPost("/moderation/citizen-reports/"+id+"/decide",{decision:approve?"PUBLISH":"REJECT"},authToken);
      if(tab===1)return apiPost("/moderation/issue-photos/"+id+"?decision="+(approve?"APPROVED":"REJECTED"),{},authToken);
      return apiPost("/moderation/reports/"+id+"/resolve",{action:approve?"DISMISS":"REMOVE_CONTENT"},authToken);
    },
    onSuccess:()=>{for(const key of ["review","issues","gallery","community-posts","notifications"])void qc.invalidateQueries({queryKey:[key]})},
    onError:e=>Alert.alert(t.brand,e.message)
  });
  const title=hi?"समीक्षा":"Review queue";
  const labels=hi?["शिकायतें","फ़ोटो","चर्चा"]:["Reports","Photos","Discussion"];
  return <>
    <Stack.Screen options={{title}}/>
    <View style={{flexDirection:"row",padding:14,gap:8}}>
      {labels.map((text,i)=><Pressable key={i} onPress={()=>setIndex(i)} style={{padding:12,borderRadius:10,backgroundColor:i===index?c.navy:c.card}}>
        <Text style={{fontWeight:"700",color:i===index?"white":c.navy}}>{text}</Text>
      </Pressable>)}
    </View>
    {!authToken||query.isError?<EmptyView title={hi?"समीक्षा उपलब्ध नहीं":"Review unavailable"}/>:
    query.isLoading?<LoadingView label={t.loading}/>:<FlatList data={query.data} keyExtractor={p=>p.id}
      contentContainerStyle={{paddingHorizontal:14,paddingBottom:40,gap:12}}
      refreshing={query.isRefetching} onRefresh={()=>void query.refetch()}
      ListEmptyComponent={<EmptyView title={hi?"कोई समीक्षा बाकी नहीं":"Queue clear"}/>}
      renderItem={({item:p})=><View style={{backgroundColor:"white",padding:16,gap:12,borderRadius:14}}>
        <Text style={{color:c.amber,fontWeight:"700"}}>{p.reason_category||p.stage} {p.observation_date}</Text>
        <Text style={{color:c.navy,fontSize:17,fontWeight:"700"}}>{p.title||p.target_type}</Text>
        {p.body&&<Text style={{color:c.textMuted}}>{p.body}</Text>}
        {index===1&&<Image source={{uri:apiBaseUrl+url+"/"+p.id,headers:{Authorization:"Bearer "+authToken}}}
          style={{height:250,backgroundColor:c.bg}} resizeMode="contain"/>}
        <View style={{flexDirection:"row",gap:14}}>
          {[true,false].map(approve=>{
            const label=approve?(index===2?(hi?"रखें":"Keep"):(hi?"मंज़ूर":"Approve")):(index===2?(hi?"हटाएँ":"Remove"):(hi?"अस्वीकार":"Reject"));
            return <Pressable key={label} disabled={review.isPending} style={{padding:12,borderRadius:10,backgroundColor:approve?c.emerald:c.red}}
              onPress={()=>Alert.alert(label+"?",p.title,[
                {text:hi?"वापस":"Cancel",style:"cancel"},
                {text:label,onPress:()=>review.mutate({id:p.id,approve,tab:index})}
              ])}><Text style={{color:"white",fontWeight:"700"}}>{label}</Text></Pressable>
          })}
        </View>
      </View>}/>}
  </>;
}
