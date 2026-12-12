import React from "react";
import { Pressable, Text, View } from "react-native";
import { Ionicons } from "@expo/vector-icons";
import { useRouter } from "expo-router";
import { useAppContext } from "../context/AppContext";
import { COLORS } from "../lib/theme";

export function AssemblyLink() {
  const {lang} = useAppContext();
  const router = useRouter();
  return <Pressable accessibilityRole="button" onPress={() => router.push("/assemblies")}
    style={{backgroundColor:COLORS.navy, padding:16, borderRadius:14, flexDirection:"row", alignItems:"center", gap:12}}>
    <Ionicons name="business-outline" size={26} color={COLORS.emeraldBorder}/>
    <View style={{flex:1, gap:4}}>
      <Text style={{fontWeight:"800", fontSize:18, color:"white"}}>{lang==="hi" ? "उत्तर प्रदेश विधानसभा" : "UP Assembly"}</Text>
      <Text style={{color:COLORS.emeraldBorder}}>{lang==="hi" ? "अपनी सीट खोजें और उम्मीदवारों की तुलना करें" : "Find your seat and compare candidates"}</Text>
    </View>
    <Ionicons name="chevron-forward" size={20} color="white"/>
  </Pressable>;
}
