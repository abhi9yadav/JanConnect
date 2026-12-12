import React from "react";
import { Pressable, ScrollView, Share, StyleSheet, Text, View } from "react-native";
import { Ionicons } from "@expo/vector-icons";
import { useLocalSearchParams, useRouter } from "expo-router";
import { useQuery } from "@tanstack/react-query";
import { Badge, DisclaimerBanner } from "../../src/components/CivicBadges";
import { EmptyView, LoadingView } from "../../src/components/EmptyState";
import { useAppContext } from "../../src/context/AppContext";
import { apiGet } from "../../src/lib/api";
import { formatINR } from "../../src/lib/i18n";
import { COLORS, RADII, SPACING } from "../../src/lib/theme";
import { AreaDashboard, GeoEntity } from "../../src/lib/types";

export default function AreaDashboardScreen() {
  const { areaId } = useLocalSearchParams<{ areaId: string }>();
  const { lang, t, followArea, unfollowArea, isFollowed } = useAppContext();
  const router = useRouter();

  const dashQuery = useQuery({
    queryKey: ["area-dashboard", areaId],
    queryFn: () => apiGet<AreaDashboard>(`/geography/${areaId}/dashboard`),
    enabled: Boolean(areaId),
  });

  if (dashQuery.isLoading) return <LoadingView label={t.loading} />;
  if (dashQuery.isError || !dashQuery.data) {
    return (
      <View style={styles.pad}>
        <EmptyView title={lang === "hi" ? "क्षेत्र नहीं मिला" : "Area not found"} />
      </View>
    );
  }

  const { entity, counts, parent_entities, child_entities, electoral_overlaps, expenditure_summary } =
    dashQuery.data;
  const followed = isFollowed(entity.id);

  async function handleShare() {
    try {
      const res = await apiGet<{ share_text_hi: string; share_text_en: string }>(
        `/share/areas/${entity.id}`
      );
      await Share.share({ message: lang === "hi" ? res.share_text_hi : res.share_text_en });
    } catch {
      await Share.share({ message: `${entity.name_en} (${entity.entity_type})` });
    }
  }

  function renderChipList(items: GeoEntity[] | undefined, title: string) {
    if (!items || items.length === 0) return null;
    return (
      <View style={styles.card}>
        <Text style={styles.sectionTitle}>{title}</Text>
        <View style={styles.chipWrap}>
          {items.map((item) => (
            <Pressable
              key={item.id}
              onPress={() => router.push(`/area/${item.id}`)}
              style={styles.areaChip}
            >
              <Text style={styles.areaChipText}>
                {lang === "hi" && item.name_hi ? item.name_hi : item.name_en} ({item.entity_type})
              </Text>
            </Pressable>
          ))}
        </View>
      </View>
    );
  }

  return (
    <ScrollView style={styles.container} contentContainerStyle={styles.content}>
      <View style={styles.card}>
        <Badge label={entity.entity_type} tone="navy" />
        <Text style={styles.title}>
          {lang === "hi" && entity.name_hi ? entity.name_hi : entity.name_en}
        </Text>
        {entity.name_hi && entity.name_hi !== entity.name_en ? (
          <Text style={styles.subTitle}>
            {lang === "hi" ? entity.name_en : entity.name_hi}
          </Text>
        ) : null}
        <Text style={styles.meta}>
          {entity.external_authority}
          {entity.lgd_code ? ` • LGD ${entity.lgd_code}` : ""}
        </Text>

        <View style={styles.actions}>
          <Pressable
            onPress={() =>
              followed
                ? unfollowArea(entity.id)
                : followArea({
                    id: entity.id,
                    name_en: entity.name_en,
                    name_hi: entity.name_hi,
                    entity_type: entity.entity_type,
                  })
            }
            style={[styles.followBtn, followed ? styles.followBtnActive : undefined]}
          >
            <Ionicons
              name={followed ? "checkmark-circle" : "add-circle-outline"}
              size={16}
              color={followed ? COLORS.white : COLORS.emerald}
            />
            <Text style={[styles.followText, followed ? styles.followTextActive : undefined]}>
              {followed ? t.following : t.followArea}
            </Text>
          </Pressable>

          <Pressable onPress={handleShare} style={styles.shareBtn}>
            <Ionicons name="share-social-outline" size={16} color={COLORS.navy} />
            <Text style={styles.shareText}>{t.share}</Text>
          </Pressable>
        </View>
      </View>

      <View style={styles.statsRow}>
        <View style={styles.statTile}>
          <Text style={styles.statValue}>{counts.published_projects}</Text>
          <Text style={styles.statLabel}>{t.projects}</Text>
        </View>
        <View style={styles.statTile}>
          <Text style={styles.statValue}>{counts.published_notices}</Text>
          <Text style={styles.statLabel}>{t.notices}</Text>
        </View>
        <View style={styles.statTile}>
          <Text style={styles.statValue}>{counts.published_schemes}</Text>
          <Text style={styles.statLabel}>{t.schemes}</Text>
        </View>
      </View>

      {expenditure_summary ? (
        <View style={styles.card}>
          <Text style={styles.sectionTitle}>
            {lang === "hi" ? "वित्तीय सारांश" : "Area Financial Summary"}
          </Text>
          <Text style={styles.expValue}>
            {formatINR(expenditure_summary.total_actual_expenditure_inr, lang)}
          </Text>
          <DisclaimerBanner text={expenditure_summary.note || t.areaExpenditureDisclaimer} />
        </View>
      ) : null}

      {renderChipList(
        parent_entities,
        lang === "hi" ? "उच्च प्रशासनिक क्षेत्र" : "Parent Administrative Areas"
      )}
      {renderChipList(
        electoral_overlaps,
        lang === "hi" ? "संबंधित निर्वाचन क्षेत्र" : "Overlapping Electoral Constituencies"
      )}
      {renderChipList(
        child_entities,
        lang === "hi" ? "अधीनस्थ क्षेत्र" : "Sub-areas"
      )}
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: COLORS.bg },
  content: { padding: SPACING.md, gap: SPACING.md, paddingBottom: 32 },
  pad: { padding: SPACING.md },
  card: {
    backgroundColor: COLORS.white,
    borderRadius: RADII.lg,
    borderWidth: 1,
    borderColor: COLORS.border,
    padding: SPACING.md,
    gap: 8,
  },
  title: { fontSize: 20, fontWeight: "700", color: COLORS.navy },
  subTitle: { fontSize: 13, color: COLORS.textMuted },
  meta: { fontSize: 12, color: COLORS.textSubtle },
  actions: { flexDirection: "row", gap: 10, paddingTop: 4 },
  followBtn: {
    flexDirection: "row",
    alignItems: "center",
    gap: 6,
    borderWidth: 1,
    borderColor: COLORS.emeraldBorder,
    backgroundColor: COLORS.emeraldSoft,
    borderRadius: RADII.md,
    paddingHorizontal: 14,
    paddingVertical: 8,
  },
  followBtnActive: { backgroundColor: COLORS.emerald, borderColor: COLORS.emerald },
  followText: { fontSize: 13, fontWeight: "700", color: COLORS.emerald },
  followTextActive: { color: COLORS.white },
  shareBtn: {
    flexDirection: "row",
    alignItems: "center",
    gap: 6,
    borderWidth: 1,
    borderColor: COLORS.border,
    borderRadius: RADII.md,
    paddingHorizontal: 14,
    paddingVertical: 8,
  },
  shareText: { fontSize: 13, fontWeight: "600", color: COLORS.navy },
  statsRow: { flexDirection: "row", gap: 10 },
  statTile: {
    flex: 1,
    backgroundColor: COLORS.white,
    borderRadius: RADII.lg,
    borderWidth: 1,
    borderColor: COLORS.border,
    padding: SPACING.md,
    alignItems: "center",
    gap: 4,
  },
  statValue: { fontSize: 20, fontWeight: "800", color: COLORS.navy },
  statLabel: { fontSize: 11, fontWeight: "600", color: COLORS.textSubtle },
  sectionTitle: { fontSize: 14, fontWeight: "700", color: COLORS.navy },
  expValue: { fontSize: 16, fontWeight: "700", color: COLORS.text },
  chipWrap: { flexDirection: "row", flexWrap: "wrap", gap: 8 },
  areaChip: {
    backgroundColor: "#F1F5F9",
    borderRadius: RADII.full,
    paddingHorizontal: 10,
    paddingVertical: 6,
  },
  areaChipText: { fontSize: 12, fontWeight: "600", color: COLORS.navy },
});
