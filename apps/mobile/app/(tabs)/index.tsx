import React, { useState } from "react";
import {
  FlatList,
  Pressable,
  RefreshControl,
  ScrollView,
  StyleSheet,
  Text,
  View,
} from "react-native";
import { Ionicons } from "@expo/vector-icons";
import { useRouter } from "expo-router";
import { useQuery } from "@tanstack/react-query";
import { DisclaimerBanner } from "../../src/components/CivicBadges";
import { EmptyView, LoadingView } from "../../src/components/EmptyState";
import { FeedCard } from "../../src/components/FeedCard";
import { useAppContext } from "../../src/context/AppContext";
import { apiGet } from "../../src/lib/api";
import { COLORS, RADII, SPACING } from "../../src/lib/theme";
import { FeedItem } from "../../src/lib/types";
import { AssemblyLink } from "../../src/components/AssemblyLink";

const ITEM_TYPES = [
  { key: "", hi: "सभी", en: "All" },
  { key: "PROJECT", hi: "विकास कार्य", en: "Projects" },
  { key: "NOTICE", hi: "सूचनाएँ", en: "Notices" },
  { key: "TENDER", hi: "निविदाएँ", en: "Tenders" },
  { key: "SCHEME", hi: "योजनाएँ", en: "Schemes" },
];

export default function FeedTabScreen() {
  const { lang, t, followedAreas } = useAppContext();
  const router = useRouter();
  const [itemType, setItemType] = useState("");
  const [selectedAreaId, setSelectedAreaId] = useState("");

  const areaIds = selectedAreaId || followedAreas.map((a) => a.id).join(",");

  const feedQuery = useQuery({
    queryKey: ["feed", areaIds, itemType],
    queryFn: () => {
      const params = new URLSearchParams({ limit: "40" });
      if (areaIds) params.set("area_ids", areaIds);
      if (itemType) params.set("item_type", itemType);
      return apiGet<{ items: FeedItem[]; total: number }>(`/feed?${params.toString()}`);
    },
  });

  const quickShortcuts: Array<{
    label: string;
    icon: keyof typeof Ionicons.glyphMap;
    route: string;
  }> = [
    { label: t.projects, icon: "construct-outline", route: "/projects" },
    { label: t.notices, icon: "document-text-outline", route: "/notices" },
    { label: t.tenders, icon: "briefcase-outline", route: "/tenders" },
    { label: t.schemes, icon: "ribbon-outline", route: "/schemes" },
    { label: t.demands, icon: "megaphone-outline", route: "/demands" },
    { label: t.reportIssue, icon: "camera-outline", route: "/report" },
    { label: t.alerts, icon: "notifications-outline", route: "/notifications" },
    { label: t.bookmarks, icon: "bookmark-outline", route: "/bookmarks" },
  ];

  const headerComponent = (
    <View style={styles.headerBlock}>
      <AssemblyLink />
      <Pressable style={styles.areaPrompt} onPress={()=>router.push("/issues")}>
        <Ionicons name="time-outline" size={20} color={COLORS.emerald}/>
        <Text style={styles.areaPromptText}>{lang==="hi"?"मेरी शिकायतें और प्रगति":"Track my reports"}</Text>
        <Ionicons name="chevron-forward" size={16} color={COLORS.emerald}/>
      </Pressable>
      <DisclaimerBanner text={t.disclaimerShort} />

      <View style={styles.shortcutGrid}>
        {quickShortcuts.map((sc) => (
          <Pressable
            key={sc.route}
            onPress={() => router.push(sc.route as never)}
            style={styles.shortcutCard}
          >
            <Ionicons name={sc.icon} size={20} color={COLORS.navy} />
            <Text style={styles.shortcutLabel} numberOfLines={1}>
              {sc.label}
            </Text>
          </Pressable>
        ))}
      </View>

      {followedAreas.length === 0 ? (
        <Pressable onPress={() => router.push("/(tabs)/explore")} style={styles.areaPrompt}>
          <Ionicons name="location-outline" size={18} color={COLORS.emerald} />
          <Text style={styles.areaPromptText}>{t.noFollowedAreas}</Text>
          <Ionicons name="chevron-forward" size={16} color={COLORS.emerald} />
        </Pressable>
      ) : (
        <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={styles.chipRow}>
          <Pressable
            onPress={() => setSelectedAreaId("")}
            style={[styles.chip, !selectedAreaId ? styles.chipActive : undefined]}
          >
            <Text style={[styles.chipText, !selectedAreaId ? styles.chipTextActive : undefined]}>
              {lang === "hi" ? "सभी चुने क्षेत्र" : "All Followed Areas"}
            </Text>
          </Pressable>
          {followedAreas.map((area) => {
            const active = selectedAreaId === area.id;
            return (
              <Pressable
                key={area.id}
                onPress={() => setSelectedAreaId(active ? "" : area.id)}
                style={[styles.chip, active ? styles.chipActive : undefined]}
              >
                <Text style={[styles.chipText, active ? styles.chipTextActive : undefined]}>
                  {lang === "hi" && area.name_hi ? area.name_hi : area.name_en}
                </Text>
              </Pressable>
            );
          })}
        </ScrollView>
      )}

      <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={styles.chipRow}>
        {ITEM_TYPES.map((cat) => {
          const active = itemType === cat.key;
          return (
            <Pressable
              key={cat.key || "ALL"}
              onPress={() => setItemType(cat.key)}
              style={[styles.filterChip, active ? styles.filterChipActive : undefined]}
            >
              <Text style={[styles.filterChipText, active ? styles.filterChipTextActive : undefined]}>
                {lang === "hi" ? cat.hi : cat.en}
              </Text>
            </Pressable>
          );
        })}
      </ScrollView>
    </View>
  );

  return (
    <FlatList
      style={styles.list}
      contentContainerStyle={styles.listContent}
      data={feedQuery.data?.items || []}
      keyExtractor={(item) => `${item.item_type}-${item.id}`}
      ListHeaderComponent={headerComponent}
      refreshControl={
        <RefreshControl
          refreshing={feedQuery.isRefetching}
          onRefresh={() => { void feedQuery.refetch(); }}
          tintColor={COLORS.emerald}
        />
      }
      renderItem={({ item }) => <FeedCard item={item} lang={lang} t={t} />}
      ItemSeparatorComponent={() => <View style={{ height: 10 }} />}
      ListEmptyComponent={
        feedQuery.isLoading ? (
          <LoadingView label={t.loading} />
        ) : feedQuery.isError ? (
          <EmptyView
            title={lang === "hi" ? "सर्वर से संपर्क नहीं हो सका" : "Could not load civic feed"}
            subtitle={(feedQuery.error as Error)?.message}
            actionLabel={t.retry}
            onAction={() => feedQuery.refetch()}
          />
        ) : (
          <EmptyView
            title={lang === "hi" ? "कोई प्रकाशित रिकॉर्ड नहीं मिला" : "No published records found"}
            subtitle={
              lang === "hi"
                ? "फ़िल्टर बदलें या कोई दूसरा क्षेत्र चुनें।"
                : "Try clearing filters or selecting another area."
            }
          />
        )
      }
    />
  );
}

const styles = StyleSheet.create({
  list: {
    flex: 1,
    backgroundColor: COLORS.bg,
  },
  listContent: {
    padding: SPACING.md,
    paddingBottom: 28,
  },
  headerBlock: {
    gap: SPACING.md,
    marginBottom: SPACING.md,
  },
  shortcutGrid: {
    flexDirection: "row",
    flexWrap: "wrap",
    gap: 8,
  },
  shortcutCard: {
    width: "23%",
    minWidth: 74,
    flexGrow: 1,
    backgroundColor: COLORS.card,
    borderRadius: RADII.md,
    borderWidth: 1,
    borderColor: COLORS.border,
    paddingVertical: 10,
    paddingHorizontal: 6,
    alignItems: "center",
    gap: 4,
  },
  shortcutLabel: {
    fontSize: 11,
    fontWeight: "600",
    color: COLORS.navy,
    textAlign: "center",
  },
  areaPrompt: {
    flexDirection: "row",
    alignItems: "center",
    gap: 8,
    backgroundColor: COLORS.emeraldSoft,
    borderColor: COLORS.emeraldBorder,
    borderWidth: 1,
    borderRadius: RADII.md,
    padding: SPACING.md,
  },
  areaPromptText: {
    flex: 1,
    fontSize: 12,
    color: COLORS.emerald,
    fontWeight: "600",
  },
  chipRow: {
    gap: 8,
  },
  chip: {
    borderRadius: RADII.full,
    borderWidth: 1,
    borderColor: COLORS.border,
    backgroundColor: COLORS.white,
    paddingHorizontal: 12,
    paddingVertical: 6,
  },
  chipActive: {
    backgroundColor: COLORS.navy,
    borderColor: COLORS.navy,
  },
  chipText: {
    fontSize: 12,
    color: COLORS.textMuted,
    fontWeight: "600",
  },
  chipTextActive: {
    color: COLORS.white,
  },
  filterChip: {
    borderRadius: RADII.md,
    borderWidth: 1,
    borderColor: COLORS.border,
    backgroundColor: COLORS.white,
    paddingHorizontal: 12,
    paddingVertical: 7,
  },
  filterChipActive: {
    backgroundColor: COLORS.emerald,
    borderColor: COLORS.emerald,
  },
  filterChipText: {
    fontSize: 12,
    color: COLORS.text,
    fontWeight: "600",
  },
  filterChipTextActive: {
    color: COLORS.white,
  },
});
