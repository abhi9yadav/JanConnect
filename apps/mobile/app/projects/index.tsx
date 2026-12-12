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
import { Badge } from "../../src/components/CivicBadges";
import { EmptyView, LoadingView } from "../../src/components/EmptyState";
import { useAppContext } from "../../src/context/AppContext";
import { apiGet } from "../../src/lib/api";
import { formatINR } from "../../src/lib/i18n";
import { COLORS, RADII, SPACING } from "../../src/lib/theme";
import { ProjectItem } from "../../src/lib/types";

export default function ProjectsListScreen() {
  const { lang, t, followedAreas } = useAppContext();
  const router = useRouter();
  const [search, setSearch] = useState("");
  const primaryAreaId = followedAreas[0]?.id;

  const projectsQuery = useQuery({
    queryKey: ["projects", primaryAreaId, search],
    queryFn: () => {
      const params = new URLSearchParams({ limit: "40" });
      if (primaryAreaId) params.set("area_id", primaryAreaId);
      if (search.trim()) params.set("q", search.trim());
      return apiGet<ProjectItem[]>(`/projects?${params.toString()}`);
    },
  });

  return (
    <FlatList
      style={styles.container}
      contentContainerStyle={styles.content}
      data={projectsQuery.data || []}
      keyExtractor={(p) => p.id}
      refreshControl={
        <RefreshControl
          refreshing={projectsQuery.isRefetching}
          onRefresh={() => { void projectsQuery.refetch(); }}
          tintColor={COLORS.emerald}
        />
      }
      ListHeaderComponent={
        <View style={styles.header}>
          <View style={styles.searchBox}>
            <Ionicons name="search" size={18} color={COLORS.textSubtle} />
            <TextInput
              value={search}
              onChangeText={setSearch}
              placeholder={lang === "hi" ? "विकास कार्य खोजें..." : "Search projects..."}
              placeholderTextColor={COLORS.textSubtle}
              style={styles.searchInput}
            />
          </View>
        </View>
      }
      renderItem={({ item }) => (
        <Pressable onPress={() => router.push(`/projects/${item.id}`)} style={styles.card}>
          <View style={styles.badges}>
            <Badge label={item.category.replace(/_/g, " ")} tone="navy" />
            <Badge label={item.official_status} tone="emerald" />
          </View>
          <Text style={styles.title}>
            {lang === "hi" && item.project_name_hi ? item.project_name_hi : item.project_name}
          </Text>
          {item.description ? (
            <Text style={styles.desc} numberOfLines={2}>
              {item.description}
            </Text>
          ) : null}
          <View style={styles.metaRow}>
            <Text style={styles.meta}>
              {t.sanctionedAmount}: {formatINR(item.sanctioned_amount, lang)}
            </Text>
          </View>
        </Pressable>
      )}
      ItemSeparatorComponent={() => <View style={{ height: 10 }} />}
      ListEmptyComponent={
        projectsQuery.isLoading ? (
          <LoadingView label={t.loading} />
        ) : (
          <EmptyView
            title={lang === "hi" ? "कोई विकास कार्य नहीं मिला" : "No projects found"}
            subtitle={lang === "hi" ? "फ़िल्टर बदलकर देखें।" : "Try another search query."}
          />
        )
      }
    />
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: COLORS.bg },
  content: { padding: SPACING.md, paddingBottom: 28 },
  header: { marginBottom: SPACING.md },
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
  badges: { flexDirection: "row", flexWrap: "wrap", gap: 6 },
  title: { fontSize: 15, fontWeight: "700", color: COLORS.text, lineHeight: 21 },
  desc: { fontSize: 13, color: COLORS.textMuted },
  metaRow: {
    paddingTop: 6,
    borderTopWidth: StyleSheet.hairlineWidth,
    borderTopColor: COLORS.border,
  },
  meta: { fontSize: 12, fontWeight: "600", color: COLORS.navy },
});
