import React, { useState } from "react";
import {
  Alert,
  FlatList,
  Linking,
  Pressable,
  RefreshControl,
  StyleSheet,
  Text,
  TextInput,
  View,
} from "react-native";
import { Ionicons } from "@expo/vector-icons";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Badge, DisclaimerBanner } from "../../src/components/CivicBadges";
import { EmptyView, LoadingView } from "../../src/components/EmptyState";
import { useAppContext } from "../../src/context/AppContext";
import { apiGet, apiPost } from "../../src/lib/api";
import { COLORS, RADII, SPACING } from "../../src/lib/theme";
import { DemandsResponse } from "../../src/lib/types";

export default function DemandsScreen() {
  const { authToken, lang, t, followedAreas } = useAppContext();
  const qc = useQueryClient();
  const [showForm, setShowForm] = useState(false);
  const [category, setCategory] = useState("WATER_SUPPLY");
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");

  const areaId = followedAreas[0]?.id;

  const query = useQuery({
    queryKey: ["demands", areaId],
    queryFn: () => {
      const params = new URLSearchParams({ limit: "40" });
      if (areaId) params.set("entity_id", areaId);
      return apiGet<DemandsResponse>(`/demands?${params.toString()}`);
    },
  });

  const createMutation = useMutation({
    mutationFn: () =>
      apiPost(
        "/demands",
        {
          entity_id: areaId,
          category,
          title: title.trim(),
          description: description.trim(),
        },
        authToken
      ),
    onSuccess: () => {
      setTitle("");
      setDescription("");
      setShowForm(false);
      qc.invalidateQueries({ queryKey: ["demands"] });
    },
    onError: (err: Error) => Alert.alert("Error", err.message),
  });

  const supportMutation = useMutation({
    mutationFn: (demandId: string) => apiPost(`/demands/${demandId}/support`, {}, authToken),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["demands"] }),
    onError: (err: Error) => Alert.alert("Error", err.message),
  });

  return (
    <FlatList
      style={styles.container}
      contentContainerStyle={styles.content}
      data={query.data?.items || []}
      keyExtractor={(d) => d.id}
      refreshControl={
        <RefreshControl refreshing={query.isRefetching} onRefresh={() => { void query.refetch(); }} tintColor={COLORS.emerald} />
      }
      ListHeaderComponent={
        <View style={styles.header}>
          <DisclaimerBanner
            text={
              query.data?.disclaimer ||
              (lang === "hi"
                ? "जन माँगें केवल नागरिक सहभागिता दर्शाती हैं, यह कोई आधिकारिक सरकारी शिकायत पोर्टल नहीं है।"
                : "Public demands reflect citizen participation, not an official government grievance filing.")
            }
          />

          {query.data?.official_grievance_portal ? (
            <Pressable
              onPress={() => Linking.openURL(query.data!.official_grievance_portal)}
              style={styles.portalBtn}
            >
              <Text style={styles.portalText}>
                {lang === "hi"
                  ? "आधिकारिक जनसुनवाई पोर्टल (jansunwai.up.nic.in) ↗"
                  : "Official Grievance Portal (jansunwai.up.nic.in) ↗"}
              </Text>
            </Pressable>
          ) : null}

          <Pressable
            onPress={() => {
              if (!authToken) {
                Alert.alert(t.brand, t.signInRequired);
                return;
              }
              if (!areaId) {
                Alert.alert(t.brand, t.noFollowedAreas);
                return;
              }
              setShowForm((v) => !v);
            }}
            style={styles.primaryBtn}
          >
            <Text style={styles.primaryBtnText}>
              {lang === "hi" ? "+ नई जन माँग जोड़ें" : "+ Raise Public Demand"}
            </Text>
          </Pressable>

          {showForm ? (
            <View style={styles.card}>
              <TextInput
                value={category}
                onChangeText={setCategory}
                placeholder="WATER_SUPPLY / ROADS / SANITATION"
                style={styles.input}
              />
              <TextInput
                value={title}
                onChangeText={setTitle}
                placeholder={lang === "hi" ? "माँग का शीर्षक" : "Demand title"}
                style={styles.input}
              />
              <TextInput
                value={description}
                onChangeText={setDescription}
                placeholder={lang === "hi" ? "विवरण लिखें..." : "Describe the civic need..."}
                multiline
                style={[styles.input, { minHeight: 80, textAlignVertical: "top" }]}
              />
              <Pressable
                onPress={() => createMutation.mutate()}
                disabled={createMutation.isPending || title.trim().length < 4 || description.trim().length < 5}
                style={styles.primaryBtn}
              >
                <Text style={styles.primaryBtnText}>{t.submit}</Text>
              </Pressable>
            </View>
          ) : null}
        </View>
      }
      renderItem={({ item }) => (
        <View style={styles.card}>
          <View style={styles.badges}>
            <Badge label={item.category} tone="navy" />
            <Badge label={item.status} tone="amber" />
          </View>
          <Text style={styles.title}>{item.title}</Text>
          <Text style={styles.desc}>{item.description}</Text>
          <View style={styles.footer}>
            <Pressable
              onPress={() => {
                if (!authToken) {
                  Alert.alert(t.brand, t.signInRequired);
                  return;
                }
                supportMutation.mutate(item.id);
              }}
              style={styles.supportBtn}
            >
              <Ionicons name="hand-right-outline" size={15} color={COLORS.emerald} />
              <Text style={styles.supportText}>
                {lang === "hi" ? "समर्थन" : "Support"} ({item.support_count})
              </Text>
            </Pressable>
            <Text style={styles.meta}>{item.created_at.slice(0, 10)}</Text>
          </View>
        </View>
      )}
      ItemSeparatorComponent={() => <View style={{ height: 10 }} />}
      ListEmptyComponent={
        query.isLoading ? (
          <LoadingView label={t.loading} />
        ) : (
          <EmptyView title={lang === "hi" ? "अभी कोई जन माँग नहीं है" : "No public demands yet"} />
        )
      }
    />
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: COLORS.bg },
  content: { padding: SPACING.md, paddingBottom: 28 },
  header: { gap: SPACING.md, marginBottom: SPACING.md },
  portalBtn: {
    backgroundColor: COLORS.white,
    borderWidth: 1,
    borderColor: COLORS.emeraldBorder,
    borderRadius: RADII.md,
    padding: SPACING.md,
    alignItems: "center",
  },
  portalText: { fontSize: 12, fontWeight: "700", color: COLORS.emerald },
  primaryBtn: {
    backgroundColor: COLORS.emerald,
    borderRadius: RADII.md,
    paddingVertical: 11,
    alignItems: "center",
  },
  primaryBtnText: { color: COLORS.white, fontSize: 13, fontWeight: "700" },
  card: {
    backgroundColor: COLORS.white,
    borderRadius: RADII.lg,
    borderWidth: 1,
    borderColor: COLORS.border,
    padding: SPACING.md,
    gap: 8,
  },
  input: {
    borderWidth: 1,
    borderColor: COLORS.border,
    borderRadius: RADII.md,
    paddingHorizontal: SPACING.md,
    paddingVertical: 8,
    fontSize: 14,
  },
  badges: { flexDirection: "row", gap: 6 },
  title: { fontSize: 15, fontWeight: "700", color: COLORS.text },
  desc: { fontSize: 13, color: COLORS.textMuted, lineHeight: 19 },
  footer: { flexDirection: "row", justifyContent: "space-between", alignItems: "center" },
  supportBtn: {
    flexDirection: "row",
    alignItems: "center",
    gap: 5,
    backgroundColor: COLORS.emeraldSoft,
    borderWidth: 1,
    borderColor: COLORS.emeraldBorder,
    borderRadius: RADII.md,
    paddingHorizontal: 10,
    paddingVertical: 6,
  },
  supportText: { fontSize: 12, fontWeight: "700", color: COLORS.emerald },
  meta: { fontSize: 11, color: COLORS.textSubtle },
});
