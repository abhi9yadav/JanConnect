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
import { apiGet } from "../../src/lib/api";
import { COLORS, RADII, SPACING } from "../../src/lib/theme";
import { CommunityItem } from "../../src/lib/types";

export default function ChaupalTabScreen() {
  const { lang, t } = useAppContext();
  const router = useRouter();
  const [search, setSearch] = useState("");

  const communitiesQuery = useQuery({
    queryKey: ["communities", search],
    queryFn: () => {
      const params = new URLSearchParams({ limit: "40" });
      if (search.trim()) params.set("q", search.trim());
      return apiGet<CommunityItem[]>(`/communities?${params.toString()}`);
    },
  });

  return (
    <FlatList
      style={styles.container}
      contentContainerStyle={styles.content}
      data={communitiesQuery.data || []}
      keyExtractor={(c) => c.id}
      refreshControl={
        <RefreshControl
          refreshing={communitiesQuery.isRefetching}
          onRefresh={() => { void communitiesQuery.refetch(); }}
          tintColor={COLORS.emerald}
        />
      }
      ListHeaderComponent={
        <View style={styles.header}>
          <DisclaimerBanner
            text={
              lang === "hi"
                ? "डिजिटल चौपाल नागरिक चर्चा मंच है। यहाँ की पोस्ट और जन माँग नागरिक सहभागिता हैं, आधिकारिक सरकारी निर्णय नहीं।"
                : "Digital Chaupal hosts citizen discussions and community polls. Posts reflect citizen participation, not official government decisions."
            }
          />

          <View style={styles.actionRow}>
            <Pressable onPress={() => router.push("/demands")} style={styles.actionTile}>
              <Ionicons name="megaphone-outline" size={18} color={COLORS.navy} />
              <Text style={styles.actionText}>{t.demands}</Text>
            </Pressable>
            <Pressable onPress={() => router.push("/report")} style={styles.actionTile}>
              <Ionicons name="camera-outline" size={18} color={COLORS.emerald} />
              <Text style={styles.actionText}>{t.reportIssue}</Text>
            </Pressable>
          </View>

          <View style={styles.searchBox}>
            <Ionicons name="search" size={18} color={COLORS.textSubtle} />
            <TextInput
              value={search}
              onChangeText={setSearch}
              placeholder={lang === "hi" ? "चौपाल या क्षेत्र खोजें..." : "Search communities..."}
              placeholderTextColor={COLORS.textSubtle}
              style={styles.searchInput}
            />
          </View>
        </View>
      }
      renderItem={({ item }) => (
        <Pressable onPress={() => router.push(`/community/${item.id}`)} style={styles.card}>
          <View style={styles.cardHeader}>
            <Badge label={item.community_type} tone="navy" />
            <Badge label={t.citizenContent} tone="amber" />
          </View>
          <Text style={styles.title}>
            {lang === "hi" && item.name_hi ? item.name_hi : item.name_en}
          </Text>
          {item.description ? (
            <Text style={styles.desc} numberOfLines={2}>
              {item.description}
            </Text>
          ) : null}
        </Pressable>
      )}
      ItemSeparatorComponent={() => <View style={{ height: 10 }} />}
      ListEmptyComponent={
        communitiesQuery.isLoading ? (
          <LoadingView label={t.loading} />
        ) : (
          <EmptyView
            title={lang === "hi" ? "कोई चौपाल नहीं मिली" : "No communities found"}
            subtitle={lang === "hi" ? "कोई दूसरा नाम खोजकर देखें।" : "Try searching with a different keyword."}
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
  actionRow: { flexDirection: "row", gap: 10 },
  actionTile: {
    flex: 1,
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "center",
    gap: 8,
    backgroundColor: COLORS.white,
    borderWidth: 1,
    borderColor: COLORS.border,
    borderRadius: RADII.md,
    paddingVertical: 11,
  },
  actionText: { fontSize: 13, fontWeight: "700", color: COLORS.navy },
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
  cardHeader: { flexDirection: "row", gap: 6 },
  title: { fontSize: 15, fontWeight: "700", color: COLORS.text },
  desc: { fontSize: 13, color: COLORS.textMuted, lineHeight: 18 },
});
