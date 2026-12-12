import React from "react";
import { FlatList, Pressable, RefreshControl, StyleSheet, Text, View } from "react-native";
import { useRouter } from "expo-router";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Badge } from "../../src/components/CivicBadges";
import { EmptyView, LoadingView } from "../../src/components/EmptyState";
import { useAppContext } from "../../src/context/AppContext";
import { apiDelete, apiGet } from "../../src/lib/api";
import { COLORS, RADII, SPACING } from "../../src/lib/theme";

interface BookmarkItem {
  id: string;
  target_type: string;
  target_id: string;
  created_at: string;
}

export default function BookmarksScreen() {
  const { authToken, lang, t } = useAppContext();
  const router = useRouter();
  const qc = useQueryClient();

  const query = useQuery({
    queryKey: ["bookmarks", authToken],
    queryFn: () => apiGet<BookmarkItem[]>("/bookmarks", authToken),
    enabled: Boolean(authToken),
  });

  const removeMutation = useMutation({
    mutationFn: (b: BookmarkItem) =>
      apiDelete(`/bookmarks/${b.target_type}/${b.target_id}`, authToken),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["bookmarks", authToken] }),
  });

  if (!authToken) {
    return (
      <View style={styles.pad}>
        <EmptyView title={t.bookmarks} subtitle={t.signInRequired} />
      </View>
    );
  }

  function openTarget(b: BookmarkItem) {
    if (b.target_type === "PROJECT") router.push(`/projects/${b.target_id}`);
    else if (b.target_type === "SCHEME") router.push(`/schemes/${b.target_id}`);
    else if (b.target_type === "NOTICE") router.push("/notices");
    else if (b.target_type === "TENDER") router.push("/tenders");
    else if (b.target_type === "AREA") router.push(`/area/${b.target_id}`);
    else if (b.target_type === "COMMUNITY") router.push(`/community/${b.target_id}`);
  }

  return (
    <FlatList
      style={styles.container}
      contentContainerStyle={styles.content}
      data={query.data || []}
      keyExtractor={(b) => b.id}
      refreshControl={
        <RefreshControl refreshing={query.isRefetching} onRefresh={() => { void query.refetch(); }} tintColor={COLORS.emerald} />
      }
      renderItem={({ item }) => (
        <Pressable onPress={() => openTarget(item)} style={styles.card}>
          <View style={styles.row}>
            <Badge label={item.target_type} tone="navy" />
            <Pressable onPress={() => removeMutation.mutate(item)}>
              <Text style={styles.remove}>{t.unfollow}</Text>
            </Pressable>
          </View>
          <Text style={styles.idText}>{item.target_id}</Text>
          <Text style={styles.date}>{item.created_at.slice(0, 10)}</Text>
        </Pressable>
      )}
      ItemSeparatorComponent={() => <View style={{ height: 10 }} />}
      ListEmptyComponent={
        query.isLoading ? (
          <LoadingView label={t.loading} />
        ) : (
          <EmptyView title={lang === "hi" ? "कोई सहेजा गया रिकॉर्ड नहीं" : "No bookmarks yet"} />
        )
      }
    />
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: COLORS.bg },
  content: { padding: SPACING.md, paddingBottom: 28 },
  pad: { padding: SPACING.md },
  card: {
    backgroundColor: COLORS.white,
    borderRadius: RADII.lg,
    borderWidth: 1,
    borderColor: COLORS.border,
    padding: SPACING.md,
    gap: 6,
  },
  row: { flexDirection: "row", justifyContent: "space-between", alignItems: "center" },
  remove: { fontSize: 12, fontWeight: "700", color: COLORS.red },
  idText: { fontSize: 13, fontWeight: "600", color: COLORS.text },
  date: { fontSize: 11, color: COLORS.textSubtle },
});
