import React, { useState } from "react";
import {
  FlatList,
  Pressable,
  RefreshControl,
  StyleSheet,
  Text,
  TextInput,
  View,
} from "react-native";
import { Ionicons } from "@expo/vector-icons";
import { useRouter } from "expo-router";
import { useQuery } from "@tanstack/react-query";
import { Badge, DisclaimerBanner } from "../../src/components/CivicBadges";
import { EmptyView, LoadingView } from "../../src/components/EmptyState";
import { useAppContext } from "../../src/context/AppContext";
import { apiGet, apiPost } from "../../src/lib/api";
import { COLORS, RADII, SPACING } from "../../src/lib/theme";
import { SchemeItem } from "../../src/lib/types";

export default function SchemesScreen() {
  const { lang, t, followedAreas } = useAppContext();
  const router = useRouter();
  const [search, setSearch] = useState("");
  const [eligKeywords, setEligKeywords] = useState("");
  const [eligResult, setEligResult] = useState<string | null>(null);

  const query = useQuery({
    queryKey: ["schemes", search],
    queryFn: () => {
      const params = new URLSearchParams({ limit: "40" });
      if (search.trim()) params.set("q", search.trim());
      return apiGet<SchemeItem[]>(`/schemes?${params.toString()}`);
    },
  });

  async function checkEligibility() {
    const kws = eligKeywords
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean);
    try {
      const res = await apiPost<{ disclaimer: string; matches: Array<{ id: string; name: string }> }>(
        "/schemes/eligibility",
        {
          area_id: followedAreas[0]?.id || null,
          keywords: kws,
        }
      );
      setEligResult(
        `${res.disclaimer}\n${
          lang === "hi" ? "संभावित मेल:" : "Matched schemes:"
        } ${res.matches.length}`
      );
    } catch (err) {
      setEligResult((err as Error).message);
    }
  }

  return (
    <FlatList
      style={styles.container}
      contentContainerStyle={styles.content}
      data={query.data || []}
      keyExtractor={(s) => s.id}
      refreshControl={
        <RefreshControl refreshing={query.isRefetching} onRefresh={() => { void query.refetch(); }} tintColor={COLORS.emerald} />
      }
      ListHeaderComponent={
        <View style={styles.header}>
          <DisclaimerBanner text={t.schemeDisclaimer} />

          <View style={styles.eligCard}>
            <Text style={styles.eligTitle}>
              {lang === "hi" ? "योजना पात्रता खोज (सूचनात्मक)" : "Scheme Eligibility Finder (Informational)"}
            </Text>
            <View style={styles.eligRow}>
              <TextInput
                value={eligKeywords}
                onChangeText={setEligKeywords}
                placeholder={lang === "hi" ? "जैसे: किसान, आवास, छात्रवृत्ति" : "e.g., farmer, housing, student"}
                placeholderTextColor={COLORS.textSubtle}
                style={styles.eligInput}
              />
              <Pressable onPress={checkEligibility} style={styles.eligBtn}>
                <Text style={styles.eligBtnText}>{lang === "hi" ? "जाँचें" : "Check"}</Text>
              </Pressable>
            </View>
            {eligResult ? <Text style={styles.eligResult}>{eligResult}</Text> : null}
          </View>

          <View style={styles.searchBox}>
            <Ionicons name="search" size={18} color={COLORS.textSubtle} />
            <TextInput
              value={search}
              onChangeText={setSearch}
              placeholder={lang === "hi" ? "योजनाएँ खोजें..." : "Search schemes..."}
              placeholderTextColor={COLORS.textSubtle}
              style={styles.searchInput}
            />
          </View>
        </View>
      }
      renderItem={({ item }) => (
        <Pressable onPress={() => router.push(`/schemes/${item.id}`)} style={styles.card}>
          <View style={styles.badges}>
            <Badge label={item.category} tone="navy" />
            <Badge label={t.officialRecord} tone="emerald" />
          </View>
          <Text style={styles.title}>
            {lang === "hi" && item.name_hi ? item.name_hi : item.name}
          </Text>
          {item.summary ? (
            <Text style={styles.desc} numberOfLines={3}>
              {item.summary}
            </Text>
          ) : null}
          <Text style={styles.meta}>{item.department || t.notAvailable}</Text>
        </Pressable>
      )}
      ItemSeparatorComponent={() => <View style={{ height: 10 }} />}
      ListEmptyComponent={
        query.isLoading ? (
          <LoadingView label={t.loading} />
        ) : (
          <EmptyView
            title={lang === "hi" ? "कोई प्रकाशित योजना उपलब्ध नहीं है" : "No published schemes available yet"}
            subtitle={
              lang === "hi"
                ? "अधिकृत योजना डेटा आयात होने पर यहाँ दिखेगा।"
                : "Schemes will appear once verified datasets are imported and published."
            }
          />
        )
      }
    />
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: COLORS.bg },
  content: { padding: SPACING.md, paddingBottom: 28 },
  header: { gap: SPACING.md, marginBottom: SPACING.md },
  eligCard: {
    backgroundColor: COLORS.white,
    borderRadius: RADII.lg,
    borderWidth: 1,
    borderColor: COLORS.border,
    padding: SPACING.md,
    gap: 8,
  },
  eligTitle: { fontSize: 13, fontWeight: "700", color: COLORS.navy },
  eligRow: { flexDirection: "row", gap: 8 },
  eligInput: {
    flex: 1,
    borderWidth: 1,
    borderColor: COLORS.border,
    borderRadius: RADII.md,
    paddingHorizontal: 10,
    paddingVertical: 7,
    fontSize: 13,
  },
  eligBtn: {
    backgroundColor: COLORS.emerald,
    borderRadius: RADII.md,
    paddingHorizontal: 14,
    justifyContent: "center",
  },
  eligBtnText: { color: COLORS.white, fontSize: 13, fontWeight: "700" },
  eligResult: { fontSize: 12, color: COLORS.textMuted, lineHeight: 17 },
  searchBox: {
    flexDirection: "row",
    alignItems: "center",
    gap: 8,
    backgroundColor: COLORS.white,
    borderWidth: 1,
    borderColor: COLORS.border,
    borderRadius: RADII.md,
    paddingHorizontal: SPACING.md,
    paddingVertical: 8,
  },
  searchInput: { flex: 1, fontSize: 14, color: COLORS.text },
  card: {
    backgroundColor: COLORS.white,
    borderRadius: RADII.lg,
    borderWidth: 1,
    borderColor: COLORS.border,
    padding: SPACING.md,
    gap: 6,
  },
  badges: { flexDirection: "row", gap: 6 },
  title: { fontSize: 15, fontWeight: "700", color: COLORS.text },
  desc: { fontSize: 13, color: COLORS.textMuted, lineHeight: 19 },
  meta: { fontSize: 11, color: COLORS.textSubtle },
});
