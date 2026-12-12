import React, { useState } from "react";
import {
  FlatList,
  Pressable,
  RefreshControl,
  ScrollView,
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
import { COLORS, RADII, SPACING } from "../../src/lib/theme";
import { GeoEntity } from "../../src/lib/types";
import { AssemblyLink } from "../../src/components/AssemblyLink";

const ENTITY_TYPES = ["ALL", "DISTRICT", "TEHSIL", "BLOCK", "VILLAGE", "PARLIAMENTARY_CONSTITUENCY", "ASSEMBLY_CONSTITUENCY"];

export default function ExploreTabScreen() {
  const { lang, t, followedAreas, followArea, unfollowArea, isFollowed } = useAppContext();
  const router = useRouter();
  const [queryText, setQueryText] = useState("");
  const [entityType, setEntityType] = useState("ALL");

  const searchMode = queryText.trim().length >= 2;

  const listQuery = useQuery({
    queryKey: ["geography-browse", queryText, entityType],
    queryFn: () => {
      if (searchMode) {
        const params = new URLSearchParams({ q: queryText.trim(), limit: "40" });
        if (entityType !== "ALL") params.set("entity_type", entityType);
        return apiGet<GeoEntity[]>(`/geography/search?${params.toString()}`);
      }
      const params = new URLSearchParams({ limit: "50" });
      if (entityType !== "ALL") params.set("entity_type", entityType);
      else params.set("entity_type", "DISTRICT");
      return apiGet<GeoEntity[]>(`/geography/entities?${params.toString()}`);
    },
  });

  function renderAreaCard({ item }: { item: GeoEntity }) {
    const followed = isFollowed(item.id);
    return (
      <Pressable onPress={() => router.push(`/area/${item.id}`)} style={styles.card}>
        <View style={styles.cardTop}>
          <View style={{ flex: 1, gap: 4 }}>
            <Badge label={item.entity_type} tone="navy" />
            <Text style={styles.name}>{lang === "hi" && item.name_hi ? item.name_hi : item.name_en}</Text>
            {item.name_hi && item.name_hi !== item.name_en ? (
              <Text style={styles.subName}>{lang === "hi" ? item.name_en : item.name_hi}</Text>
            ) : null}
          </View>
          <Pressable
            onPress={() =>
              followed
                ? unfollowArea(item.id)
                : followArea({
                    id: item.id,
                    name_en: item.name_en,
                    name_hi: item.name_hi,
                    entity_type: item.entity_type,
                  })
            }
            style={[styles.followBtn, followed ? styles.followBtnActive : undefined]}
          >
            <Ionicons
              name={followed ? "checkmark-circle" : "add-circle-outline"}
              size={15}
              color={followed ? COLORS.white : COLORS.emerald}
            />
            <Text style={[styles.followText, followed ? styles.followTextActive : undefined]}>
              {followed ? t.following : t.followArea}
            </Text>
          </Pressable>
        </View>
        {item.lgd_code || item.external_code ? (
          <Text style={styles.meta}>
            {item.lgd_code ? `LGD: ${item.lgd_code}` : `${item.external_authority}: ${item.external_code}`}
          </Text>
        ) : null}
      </Pressable>
    );
  }

  return (
    <FlatList
      style={styles.container}
      contentContainerStyle={styles.content}
      data={listQuery.data || []}
      keyExtractor={(item) => item.id}
      refreshControl={
        <RefreshControl
          refreshing={listQuery.isRefetching}
          onRefresh={() => { void listQuery.refetch(); }}
          tintColor={COLORS.emerald}
        />
      }
      ListHeaderComponent={
        <View style={styles.header}>
          <AssemblyLink />
          <View style={styles.searchBox}>
            <Ionicons name="search" size={18} color={COLORS.textSubtle} />
            <TextInput
              value={queryText}
              onChangeText={setQueryText}
              placeholder={t.searchPlaceholder}
              placeholderTextColor={COLORS.textSubtle}
              style={styles.searchInput}
            />
            {queryText ? (
              <Pressable onPress={() => setQueryText("")}>
                <Ionicons name="close-circle" size={18} color={COLORS.textSubtle} />
              </Pressable>
            ) : null}
          </View>

          <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={styles.typeRow}>
            {ENTITY_TYPES.map((et) => {
              const active = entityType === et;
              return (
                <Pressable
                  key={et}
                  onPress={() => setEntityType(et)}
                  style={[styles.typeChip, active ? styles.typeChipActive : undefined]}
                >
                  <Text style={[styles.typeText, active ? styles.typeTextActive : undefined]}>
                    {et.replace(/_/g, " ")}
                  </Text>
                </Pressable>
              );
            })}
          </ScrollView>

          {followedAreas.length > 0 ? (
            <View style={styles.followedSection}>
              <Text style={styles.sectionTitle}>{t.followedAreas}</Text>
              <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={styles.typeRow}>
                {followedAreas.map((fa) => (
                  <Pressable
                    key={fa.id}
                    onPress={() => router.push(`/area/${fa.id}`)}
                    style={styles.followedPill}
                  >
                    <Ionicons name="location" size={13} color={COLORS.emerald} />
                    <Text style={styles.followedPillText}>
                      {lang === "hi" && fa.name_hi ? fa.name_hi : fa.name_en}
                    </Text>
                  </Pressable>
                ))}
              </ScrollView>
            </View>
          ) : null}
        </View>
      }
      renderItem={renderAreaCard}
      ItemSeparatorComponent={() => <View style={{ height: 10 }} />}
      ListEmptyComponent={
        listQuery.isLoading ? (
          <LoadingView label={t.loading} />
        ) : (
          <EmptyView
            title={lang === "hi" ? "कोई क्षेत्र नहीं मिला" : "No areas found"}
            subtitle={
              lang === "hi"
                ? "नाम या प्रकार बदलकर पुनः खोजें (जैसे ब्लॉक, तहसील, गाँव)।"
                : "Try another name or entity type (Block, Tehsil, Village)."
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
  typeRow: { gap: 8 },
  typeChip: {
    backgroundColor: COLORS.white,
    borderWidth: 1,
    borderColor: COLORS.border,
    borderRadius: RADII.full,
    paddingHorizontal: 12,
    paddingVertical: 6,
  },
  typeChipActive: { backgroundColor: COLORS.navy, borderColor: COLORS.navy },
  typeText: { fontSize: 11, fontWeight: "600", color: COLORS.textMuted },
  typeTextActive: { color: COLORS.white },
  followedSection: { gap: 6 },
  sectionTitle: { fontSize: 12, fontWeight: "700", color: COLORS.navy },
  followedPill: {
    flexDirection: "row",
    alignItems: "center",
    gap: 5,
    backgroundColor: COLORS.emeraldSoft,
    borderColor: COLORS.emeraldBorder,
    borderWidth: 1,
    borderRadius: RADII.full,
    paddingHorizontal: 10,
    paddingVertical: 5,
  },
  followedPillText: { fontSize: 12, fontWeight: "600", color: COLORS.emerald },
  card: {
    backgroundColor: COLORS.white,
    borderRadius: RADII.lg,
    borderWidth: 1,
    borderColor: COLORS.border,
    padding: SPACING.md,
    gap: 6,
  },
  cardTop: { flexDirection: "row", alignItems: "flex-start", gap: 10 },
  name: { fontSize: 15, fontWeight: "700", color: COLORS.text },
  subName: { fontSize: 12, color: COLORS.textSubtle },
  followBtn: {
    flexDirection: "row",
    alignItems: "center",
    gap: 4,
    borderWidth: 1,
    borderColor: COLORS.emeraldBorder,
    backgroundColor: COLORS.emeraldSoft,
    borderRadius: RADII.md,
    paddingHorizontal: 10,
    paddingVertical: 6,
  },
  followBtnActive: { backgroundColor: COLORS.emerald, borderColor: COLORS.emerald },
  followText: { fontSize: 12, fontWeight: "600", color: COLORS.emerald },
  followTextActive: { color: COLORS.white },
  meta: { fontSize: 11, color: COLORS.textSubtle },
});
