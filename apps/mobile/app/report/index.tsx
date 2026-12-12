import React, { useState } from "react";
import {
  Alert,
  Image,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  View,
} from "react-native";
import * as ImagePicker from "expo-image-picker";
import * as Location from "expo-location";
import { useLocalSearchParams, useRouter } from "expo-router";
import { DisclaimerBanner } from "../../src/components/CivicBadges";
import { useAppContext } from "../../src/context/AppContext";
import { useQueryClient } from "@tanstack/react-query";
import { apiRequest } from "../../src/lib/api";
import { COLORS, RADII, SPACING } from "../../src/lib/theme";

export default function CitizenReportScreen() {
  const { projectId,area,name } = useLocalSearchParams<{ projectId?: string;area?:string;name?:string }>();
  const qc=useQueryClient();
  const { authToken, lang, t, followedAreas } = useAppContext();
  const router = useRouter();

  const [selectedEntityId, setSelectedEntityId] = useState(area || followedAreas[0]?.id || "");
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [observationDate, setObservationDate] = useState(new Date().toISOString().slice(0, 10));
  const [coords, setCoords] = useState<{ latitude: number; longitude: number } | null>(null);
  const [photoUri, setPhotoUri] = useState<string | null>(null);
  const [photoName, setPhotoName] = useState<string>("evidence.jpg");
  const [photoMime, setPhotoMime] = useState<string>("image/jpeg");
  const [submitting, setSubmitting] = useState(false);

  async function pickPhoto() {
    const perm = await ImagePicker.requestMediaLibraryPermissionsAsync();
    if (!perm.granted) {
      Alert.alert(t.brand, lang === "hi" ? "फ़ोटो अनुमति आवश्यक है।" : "Media permission is required.");
      return;
    }
    const res = await ImagePicker.launchImageLibraryAsync({
      mediaTypes: ["images"],
      quality: 0.75,
    });
    if (!res.canceled && res.assets[0]) {
      const asset = res.assets[0];
      setPhotoUri(asset.uri);
      setPhotoName(asset.fileName || "observation.jpg");
      setPhotoMime(asset.mimeType || "image/jpeg");
    }
  }

  async function captureGps() {
    const perm = await Location.requestForegroundPermissionsAsync();
    if (!perm.granted) {
      Alert.alert(t.brand, lang === "hi" ? "लोकेशन अनुमति आवश्यक है।" : "Location permission is required.");
      return;
    }
    const pos = await Location.getCurrentPositionAsync({});
    setCoords({
      latitude: Number(pos.coords.latitude.toFixed(6)),
      longitude: Number(pos.coords.longitude.toFixed(6)),
    });
  }

  async function submitReport() {
    if (!authToken) {
      Alert.alert(t.brand, t.signInRequired);
      return;
    }
    if (!selectedEntityId) {
      Alert.alert(t.brand, t.noFollowedAreas);
      return;
    }
    setSubmitting(true);
    try {
      const matches=await apiRequest<{id:string;title:string;date:string}[]>("/issues/similar?entity_id="+selectedEntityId+"&title="+encodeURIComponent(title.trim()),{token:authToken});
      if(matches.length){
        const proceed=await new Promise<boolean>(resolve=>Alert.alert(
          lang==="hi"?"मिलती-जुलती शिकायतें":"Similar reports nearby",
          matches.map(m=>m.title+" · "+m.date).join("\n"),
          [{text:lang==="hi"?"वापस":"Cancel",style:"cancel",onPress:()=>resolve(false)},
           {text:lang==="hi"?"अलग समस्या है":"Different issue",onPress:()=>resolve(true)}],
          {cancelable:false}));
        if(!proceed)return;
      }
      const fd = new FormData();
      fd.append("entity_id", selectedEntityId);
      fd.append("title", title.trim());
      fd.append("description", description.trim());
      fd.append("observation_date", observationDate);
      if (projectId) fd.append("project_id", projectId);
      if (coords) {
        fd.append("latitude", String(coords.latitude));
        fd.append("longitude", String(coords.longitude));
      }
      if (photoUri) {
        fd.append("before_photo", {
          uri: photoUri,
          name: photoName,
          type: photoMime,
        } as unknown as Blob);
      }
      const created=await apiRequest<{id:string}>("/citizen-reports", {
        method: "POST",
        formData: fd,
        token: authToken,
      });
      Alert.alert(
        t.brand,
        lang === "hi"
          ? "ज़मीनी रिपोर्ट मॉडरेशन समीक्षा के लिए दर्ज हो गई।"
          : "Citizen observation submitted for moderation review."
      );
      await qc.invalidateQueries({queryKey:["issues"]});
      router.replace({pathname:"/issues",params:{mine:"1",report:created.id,area:selectedEntityId,
        name:name||followedAreas.find(a=>a.id===selectedEntityId)?.name_en||""}});
    } catch (err) {
      Alert.alert("Error", (err as Error).message);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <ScrollView style={styles.container} contentContainerStyle={styles.content}>
      <DisclaimerBanner
        text={
          lang === "hi"
            ? "किसी निजी व्यक्ति, पहचान पत्र या संवेदनशील दस्तावेज़ की फ़ोटो न अपलोड करें। नागरिक रिपोर्ट आधिकारिक सरकारी स्थिति को स्वतः नहीं बदलती।"
            : "Do not upload photos of private individuals or identity documents. Citizen observations undergo moderation and never overwrite official records."
        }
      />

      <View style={styles.card}>
        <Text style={styles.label}>{lang === "hi" ? "क्षेत्र चुनें" : "Select Area"}</Text>
        {area ? <Text style={styles.label}>{name||area}</Text> : followedAreas.length === 0 ? (
          <Pressable onPress={() => router.push("/(tabs)/explore")} style={styles.secondaryBtn}>
            <Text style={styles.secondaryText}>{t.selectArea}</Text>
          </Pressable>
        ) : (
          <View style={styles.areaChips}>
            {followedAreas.map((a) => {
              const active = selectedEntityId === a.id;
              return (
                <Pressable
                  key={a.id}
                  onPress={() => setSelectedEntityId(a.id)}
                  style={[styles.chip, active ? styles.chipActive : undefined]}
                >
                  <Text style={[styles.chipText, active ? styles.chipTextActive : undefined]}>
                    {lang === "hi" && a.name_hi ? a.name_hi : a.name_en}
                  </Text>
                </Pressable>
              );
            })}
          </View>
        )}

        <Text style={styles.label}>{lang === "hi" ? "अवलोकन शीर्षक" : "Observation Title"}</Text>
        <TextInput
          value={title}
          onChangeText={setTitle}
          placeholder={lang === "hi" ? "जैसे: नाली निर्माण अधूरा है" : "e.g., Drain construction incomplete"}
          style={styles.input}
        />

        <Text style={styles.label}>{lang === "hi" ? "विवरण" : "Description"}</Text>
        <TextInput
          value={description}
          onChangeText={setDescription}
          placeholder={lang === "hi" ? "स्थल की वास्तविक स्थिति लिखें..." : "Describe what you observed on the ground..."}
          multiline
          style={[styles.input, { minHeight: 90, textAlignVertical: "top" }]}
        />

        <Text style={styles.label}>{lang === "hi" ? "तिथि (YYYY-MM-DD)" : "Observation Date"}</Text>
        <TextInput value={observationDate} onChangeText={setObservationDate} style={styles.input} />

        <View style={styles.rowBtns}>
          <Pressable onPress={captureGps} style={styles.secondaryBtn}>
            <Text style={styles.secondaryText}>
              {coords
                ? `GPS: ${coords.latitude}, ${coords.longitude}`
                : lang === "hi"
                  ? "GPS लोकेशन जोड़ें"
                  : "Attach GPS"}
            </Text>
          </Pressable>
          <Pressable onPress={pickPhoto} style={styles.secondaryBtn}>
            <Text style={styles.secondaryText}>
              {lang === "hi" ? "फ़ोटो चुनें" : "Attach Photo"}
            </Text>
          </Pressable>
        </View>

        <Text style={styles.label}>{lang==="hi"?"पहले की फ़ोटो · बाद की फ़ोटो मेरी शिकायतें में जोड़ें":"Before photo · Add the after photo in My reports"}</Text>
        {photoUri ? <Image source={{ uri: photoUri }} style={styles.preview} /> : null}

        <Pressable
          onPress={submitReport}
          disabled={submitting || title.trim().length < 4 || description.trim().length < 5}
          style={styles.primaryBtn}
        >
          <Text style={styles.primaryText}>{submitting ? t.loading : t.submit}</Text>
        </Pressable>
      </View>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: COLORS.bg },
  content: { padding: SPACING.md, gap: SPACING.md, paddingBottom: 32 },
  card: {
    backgroundColor: COLORS.white,
    borderRadius: RADII.lg,
    borderWidth: 1,
    borderColor: COLORS.border,
    padding: SPACING.md,
    gap: 10,
  },
  label: { fontSize: 12, fontWeight: "700", color: COLORS.navy },
  areaChips: { flexDirection: "row", flexWrap: "wrap", gap: 8 },
  chip: {
    borderWidth: 1,
    borderColor: COLORS.border,
    borderRadius: RADII.full,
    paddingHorizontal: 12,
    paddingVertical: 6,
  },
  chipActive: { backgroundColor: COLORS.navy, borderColor: COLORS.navy },
  chipText: { fontSize: 12, color: COLORS.textMuted, fontWeight: "600" },
  chipTextActive: { color: COLORS.white },
  input: {
    borderWidth: 1,
    borderColor: COLORS.border,
    borderRadius: RADII.md,
    paddingHorizontal: SPACING.md,
    paddingVertical: 9,
    fontSize: 14,
  },
  rowBtns: { flexDirection: "row", flexWrap: "wrap", gap: 8 },
  secondaryBtn: {
    borderWidth: 1,
    borderColor: COLORS.border,
    borderRadius: RADII.md,
    paddingHorizontal: 12,
    paddingVertical: 8,
  },
  secondaryText: { fontSize: 12, fontWeight: "600", color: COLORS.navy },
  preview: { width: "100%", height: 180, borderRadius: RADII.md },
  primaryBtn: {
    backgroundColor: COLORS.emerald,
    borderRadius: RADII.md,
    paddingVertical: 12,
    alignItems: "center",
    marginTop: 4,
  },
  primaryText: { color: COLORS.white, fontSize: 14, fontWeight: "700" },
});
