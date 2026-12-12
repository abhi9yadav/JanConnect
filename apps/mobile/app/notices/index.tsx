import React, { useState } from "react";
import {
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
import { useQuery } from "@tanstack/react-query";
import { BookmarkButton } from "../../src/components/BookmarkButton";
import { Badge } from "../../src/components/CivicBadges";
import { EmptyView, LoadingView } from "../../src/components/EmptyState";
import { useAppContext } from "../../src/context/AppContext";
import { apiGet } from "../../src/lib/api";
import { formatDateShort } from "../../src/lib/i18n";
import { COLORS, RADII, SPACING } from "../../src/lib/theme";
import { NoticeItem } from "../../src/lib/types";

export default function NoticesScreen() {
  const { lang, t, followedAreas } = useAppContext();
  const [search, setSearch] = useState("");
  const primaryAreaId = followedAreas[0]?.id;

  const query = useQuery({
    queryKey: ["notices", primaryAreaId, search],
    queryFn: () => {
      const params = new URLSearchParams({ limit: "40" });
      if (primaryAreaId) params.set("area_id", primaryAreaId);
      if (search.trim()) params.set("q", search.trim());
      return apiGet<NoticeItem[]>(`/notices?${params.toString()}`);
    },
  });

  return (
    <FlatList
      style={styles.container}
      contentContainerStyle={styles.content}
      data={query.data || []}
      keyExtractor={(n) => n.id}
      refreshControl={
        <RefreshControl refreshing={query.isRefetching} onRefresh={() => { void query.refetch(); }} tintColor={COLORS.emerald} />
      }
      ListHeaderComponent={
        <View style={styles.searchBox}>
          <Ionicons name="search" size={18} color={COLORS.textSubtle} />
          <TextInput
            value={search}
            onChangeText={setSearch}
            placeholder={lang === "hi" ? "आधिकारिक सूचनाएँ खोजें..." : "Search official notices..."}
            placeholderTextColor={COLORS.textSubtle}
            style={styles.searchInput}
          />
        </View>
      }
      renderItem={({ item }) => (
        <View style={styles.card}>
          <View style={styles.badges}>
            <Badge label={item.notice_type} tone="navy" />
            <Badge label={t.officialRecord} tone="emerald" />
            {item.is_archived ? <Badge label="ARCHIVED" tone="slate" /> : null}
          </View>
          <Text style={styles.title}>
            {lang === "hi" && item.title_hi ? item.title_hi : item.title}
          </Text>
          {item.description ? <Text style={styles.desc}>{item.description}</Text> : null}
          <Text style={styles.meta}>
            {item.department || (lang === "hi" ? "विभाग" : "Department")} • {formatDateShort(item.published_date, lang)}
          </Text>
          <View style={styles.actions}>
            <BookmarkButton targetType="NOTICE" targetId={item.id} />
            {item.source_url ? (
              <Pressable onPress={() => Linking.openURL(item.source_url!)} style={styles.linkBtn}>
                <Text style={styles.linkText}>{t.sourceLabel} ↗</Text>
              </Pressable>
            ) : null}
            {item.attachment_urls && item.attachment_urls[0] ? (
              <Pressable onPress={() => Linking.openURL(item.attachment_urls![0])} style={styles.linkBtn}>
                <Text style={styles.linkText}>PDF ↗</Text>
              </Pressable>
            ) : null}
          </View>
        </View>
      )}
      ItemSeparatorComponent={() => <View style={{ height: 10 }} />}
      ListEmptyComponent={
        query.isLoading ? (
          <LoadingView label={t.loading} />
        ) : (
          <EmptyView title={lang === "hi" ? "कोई सूचना नहीं मिली" : "No notices found"} />
        )
      }
    />
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: COLORS.bg },
  content: { padding: SPACING.md, paddingBottom: 28 },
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
    marginBottom: SPACING.md,
  },
  searchInput: { flex: 1, fontSize: 14, color: COLORS.text },
  card: {
    backgroundColor: COLORS.white,
    borderRadius: RADII.lg,
    borderWidth: 1,
    borderColor: COLORS.border,
    padding: SPACING.md,
    gap: 8,
  },
  badges: { flexDirection: "row", flexWrap: "wrap", gap: 6 },
  title: { fontSize: 15, fontWeight: "700", color: COLORS.text, lineHeight: 21 },
  desc: { fontSize: 13, color: COLORS.textMuted, lineHeight: 19 },
  meta: { fontSize: 11, color: COLORS.textSubtle },
  actions: { flexDirection: "row", flexWrap: "wrap", alignItems: "center", gap: 10 },
  linkBtn: { paddingVertical: 5 },
  linkText: { fontSize: 12, fontWeight: "600", color: COLORS.emerald, textDecorationLine: "underline" },
});
