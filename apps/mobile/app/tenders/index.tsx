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
import { useRouter } from "expo-router";
import { useQuery } from "@tanstack/react-query";
import { BookmarkButton } from "../../src/components/BookmarkButton";
import { Badge } from "../../src/components/CivicBadges";
import { EmptyView, LoadingView } from "../../src/components/EmptyState";
import { useAppContext } from "../../src/context/AppContext";
import { apiGet } from "../../src/lib/api";
import { formatDateShort, formatINR } from "../../src/lib/i18n";
import { COLORS, RADII, SPACING } from "../../src/lib/theme";
import { TenderItem } from "../../src/lib/types";

export default function TendersScreen() {
  const { lang, t } = useAppContext();
  const router = useRouter();
  const [search, setSearch] = useState("");

  const query = useQuery({
    queryKey: ["tenders", search],
    queryFn: () => {
      const params = new URLSearchParams({ limit: "40" });
      if (search.trim()) params.set("q", search.trim());
      return apiGet<TenderItem[]>(`/tenders?${params.toString()}`);
    },
  });

  return (
    <FlatList
      style={styles.container}
      contentContainerStyle={styles.content}
      data={query.data || []}
      keyExtractor={(td) => td.id}
      refreshControl={
        <RefreshControl refreshing={query.isRefetching} onRefresh={() => { void query.refetch(); }} tintColor={COLORS.emerald} />
      }
      ListHeaderComponent={
        <View style={styles.searchBox}>
          <Ionicons name="search" size={18} color={COLORS.textSubtle} />
          <TextInput
            value={search}
            onChangeText={setSearch}
            placeholder={lang === "hi" ? "निविदाएँ खोजें..." : "Search published tenders..."}
            placeholderTextColor={COLORS.textSubtle}
            style={styles.searchInput}
          />
        </View>
      }
      renderItem={({ item }) => (
        <View style={styles.card}>
          <View style={styles.badges}>
            <Badge label={item.status} tone="navy" />
            <Badge label={t.officialRecord} tone="emerald" />
            {item.nit_number ? <Badge label={`NIT: ${item.nit_number}`} tone="slate" /> : null}
          </View>
          <Text style={styles.title}>{item.title}</Text>
          <Text style={styles.meta}>
            {t.tenderValue}: {formatINR(item.estimated_value_inr, lang)}
          </Text>
          <Text style={styles.meta}>
            {lang === "hi" ? "अंतिम तिथि:" : "Closing:"} {formatDateShort(item.closing_date, lang)} •{" "}
            {item.department || t.notAvailable}
          </Text>
          <View style={styles.actions}>
            <BookmarkButton targetType="TENDER" targetId={item.id} />
            {item.project_id ? (
              <Pressable onPress={() => router.push(`/projects/${item.project_id}`)} style={styles.projBtn}>
                <Text style={styles.projText}>{lang === "hi" ? "परियोजना देखें" : "View Project"}</Text>
              </Pressable>
            ) : null}
            {item.source_url ? (
              <Pressable onPress={() => Linking.openURL(item.source_url!)}>
                <Text style={styles.linkText}>{t.sourceLabel} ↗</Text>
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
          <EmptyView title={lang === "hi" ? "कोई निविदा नहीं मिली" : "No tenders found"} />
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
    gap: 7,
  },
  badges: { flexDirection: "row", flexWrap: "wrap", gap: 6 },
  title: { fontSize: 15, fontWeight: "700", color: COLORS.text, lineHeight: 21 },
  meta: { fontSize: 12, color: COLORS.textMuted },
  actions: { flexDirection: "row", flexWrap: "wrap", alignItems: "center", gap: 10, paddingTop: 4 },
  projBtn: {
    backgroundColor: COLORS.navy,
    borderRadius: RADII.md,
    paddingHorizontal: 10,
    paddingVertical: 6,
  },
  projText: { color: COLORS.white, fontSize: 12, fontWeight: "600" },
  linkText: { fontSize: 12, fontWeight: "600", color: COLORS.emerald, textDecorationLine: "underline" },
});
