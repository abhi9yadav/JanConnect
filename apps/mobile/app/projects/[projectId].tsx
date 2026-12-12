import React from "react";
import { Linking, Pressable, ScrollView, Share, StyleSheet, Text, View } from "react-native";
import { Ionicons } from "@expo/vector-icons";
import { useLocalSearchParams, useRouter } from "expo-router";
import { useQuery } from "@tanstack/react-query";
import { BookmarkButton } from "../../src/components/BookmarkButton";
import { Badge } from "../../src/components/CivicBadges";
import { EmptyView, LoadingView } from "../../src/components/EmptyState";
import { useAppContext } from "../../src/context/AppContext";
import { apiGet } from "../../src/lib/api";
import { formatDateShort, formatINR } from "../../src/lib/i18n";
import { COLORS, RADII, SPACING } from "../../src/lib/theme";
import { CitizenReportItem, ProjectItem, TimelineEvent } from "../../src/lib/types";

export default function ProjectDetailScreen() {
  const { projectId } = useLocalSearchParams<{ projectId: string }>();
  const { lang, t } = useAppContext();
  const router = useRouter();

  const projQuery = useQuery({
    queryKey: ["project", projectId],
    queryFn: () => apiGet<ProjectItem>(`/projects/${projectId}`),
    enabled: Boolean(projectId),
  });

  const timelineQuery = useQuery({
    queryKey: ["project-timeline", projectId],
    queryFn: () => apiGet<TimelineEvent[]>(`/projects/${projectId}/timeline`),
    enabled: Boolean(projectId),
  });

  const reportsQuery = useQuery({
    queryKey: ["project-reports", projectId],
    queryFn: () => apiGet<CitizenReportItem[]>(`/projects/${projectId}/reports`),
    enabled: Boolean(projectId),
  });

  if (projQuery.isLoading) return <LoadingView label={t.loading} />;
  if (projQuery.isError || !projQuery.data) {
    return (
      <View style={styles.pad}>
        <EmptyView title={lang === "hi" ? "परियोजना नहीं मिली" : "Published project not found"} />
      </View>
    );
  }

  const p = projQuery.data;
  const displayName = lang === "hi" && p.project_name_hi ? p.project_name_hi : p.project_name;

  async function handleShare() {
    try {
      const summary = await apiGet<{ share_text_hi: string; share_text_en: string }>(
        `/share/projects/${p.id}`
      );
      await Share.share({
        message: lang === "hi" ? summary.share_text_hi : summary.share_text_en,
      });
    } catch {
      await Share.share({ message: `${displayName} — ${p.official_status}` });
    }
  }

  const financials = [
    { label: t.sanctionedAmount, value: formatINR(p.sanctioned_amount, lang) },
    { label: t.tenderValue, value: formatINR(p.tender_value, lang) },
    { label: t.awardedAmount, value: formatINR(p.awarded_contract_amount, lang) },
    { label: t.releasedAmount, value: formatINR(p.released_amount, lang) },
    { label: t.actualExpenditure, value: formatINR(p.actual_expenditure, lang) },
  ];

  return (
    <ScrollView style={styles.container} contentContainerStyle={styles.content}>
      <View style={styles.card}>
        <View style={styles.badges}>
          <Badge label={p.category.replace(/_/g, " ")} tone="navy" />
          <Badge label={`${t.officialStatus}: ${p.official_status}`} tone="emerald" />
          <Badge label={p.provenance_label} tone="slate" />
        </View>

        <Text style={styles.title}>{displayName}</Text>
        <Text style={styles.desc}>{p.description || t.notAvailable}</Text>

        <View style={styles.metaGrid}>
          <Text style={styles.metaLine}>
            {lang === "hi" ? "विभाग:" : "Department:"} <Text style={styles.bold}>{p.department || t.notAvailable}</Text>
          </Text>
          <Text style={styles.metaLine}>
            {lang === "hi" ? "संदर्भ:" : "Reference:"} <Text style={styles.bold}>{p.external_project_reference || t.notAvailable}</Text>
          </Text>
          <Text style={styles.metaLine}>
            {lang === "hi" ? "वित्तीय वर्ष:" : "Financial Year:"} <Text style={styles.bold}>{p.financial_year || t.notAvailable}</Text>
          </Text>
        </View>

        {p.locations && p.locations.length > 0 ? (
          <View style={styles.locWrap}>
            {p.locations.map((loc) => (
              <Pressable
                key={loc.entity_id}
                onPress={() => router.push(`/area/${loc.entity_id}`)}
                style={styles.locPill}
              >
                <Text style={styles.locText}>
                  {lang === "hi" && loc.name_hi ? loc.name_hi : loc.name_en} ({loc.entity_type})
                </Text>
              </Pressable>
            ))}
          </View>
        ) : null}

        <View style={styles.actionBar}>
          <BookmarkButton targetType="PROJECT" targetId={p.id} />
          <Pressable onPress={handleShare} style={styles.shareBtn}>
            <Ionicons name="share-social-outline" size={15} color={COLORS.navy} />
            <Text style={styles.shareText}>{t.share}</Text>
          </Pressable>
          <Pressable
            onPress={() => router.push(`/report?projectId=${p.id}` as never)}
            style={styles.reportBtn}
          >
            <Ionicons name="camera-outline" size={15} color={COLORS.white} />
            <Text style={styles.reportText}>{t.reportIssue}</Text>
          </Pressable>
        </View>
      </View>

      <View style={styles.card}>
        <Text style={styles.sectionTitle}>
          {lang === "hi" ? "वित्तीय विवरण" : "Financial Breakdown"}
        </Text>
        <View style={styles.finGrid}>
          {financials.map((f) => (
            <View key={f.label} style={styles.finTile}>
              <Text style={styles.finLabel}>{f.label}</Text>
              <Text style={styles.finValue}>{f.value}</Text>
            </View>
          ))}
        </View>
      </View>

      <View style={styles.card}>
        <Text style={styles.sectionTitle}>{t.timelineTitle}</Text>
        {timelineQuery.data && timelineQuery.data.length > 0 ? (
          timelineQuery.data.map((ev) => (
            <View key={ev.id} style={styles.timelineItem}>
              <View style={styles.badges}>
                <Badge label={ev.event_type} tone="emerald" />
                <Text style={styles.metaDate}>{formatDateShort(ev.event_date, lang)}</Text>
              </View>
              <Text style={styles.timelineTitle}>{ev.title}</Text>
              {ev.source_url ? (
                <Pressable onPress={() => Linking.openURL(ev.source_url!)}>
                  <Text style={styles.linkText}>{t.sourceLabel} ↗</Text>
                </Pressable>
              ) : null}
            </View>
          ))
        ) : (
          <Text style={styles.muted}>{t.notAvailable}</Text>
        )}
      </View>

      {p.source_references && p.source_references.length > 0 ? (
        <View style={styles.card}>
          <Text style={styles.sectionTitle}>
            {lang === "hi" ? "मूल सरकारी स्रोत" : "Official Source References"}
          </Text>
          {p.source_references.map((sr, idx) =>
            sr.source_url ? (
              <Pressable key={`${sr.source_url}-${idx}`} onPress={() => Linking.openURL(sr.source_url!)}>
                <Text style={styles.linkText}>
                  {sr.source_key ? `${sr.source_key}: ` : ""}{sr.source_url}
                </Text>
              </Pressable>
            ) : null
          )}
        </View>
      ) : null}

      <View style={styles.card}>
        <Text style={styles.sectionTitle}>
          {t.citizenContent} ({reportsQuery.data?.length || 0})
        </Text>
        {reportsQuery.data && reportsQuery.data.length > 0 ? (
          reportsQuery.data.map((r) => (
            <View key={r.id} style={styles.obsItem}>
              <Badge label={r.provenance_label} tone="amber" />
              <Text style={styles.obsTitle}>{r.title}</Text>
              <Text style={styles.desc}>{r.description}</Text>
              <Text style={styles.metaDate}>{r.observation_date}</Text>
            </View>
          ))
        ) : (
          <Text style={styles.muted}>
            {lang === "hi"
              ? "अभी तक कोई प्रकाशित नागरिक अवलोकन नहीं है।"
              : "No published citizen observations yet."}
          </Text>
        )}
      </View>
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
    gap: 10,
  },
  badges: { flexDirection: "row", flexWrap: "wrap", gap: 6, alignItems: "center" },
  title: { fontSize: 18, fontWeight: "700", color: COLORS.navy, lineHeight: 24 },
  desc: { fontSize: 13, color: COLORS.textMuted, lineHeight: 19 },
  metaGrid: { gap: 4 },
  metaLine: { fontSize: 12, color: COLORS.textSubtle },
  bold: { fontWeight: "700", color: COLORS.text },
  locWrap: { flexDirection: "row", flexWrap: "wrap", gap: 6 },
  locPill: {
    backgroundColor: "#F1F5F9",
    borderRadius: RADII.full,
    paddingHorizontal: 10,
    paddingVertical: 5,
  },
  locText: { fontSize: 12, fontWeight: "600", color: COLORS.navy },
  actionBar: { flexDirection: "row", flexWrap: "wrap", gap: 8, paddingTop: 4 },
  shareBtn: {
    flexDirection: "row",
    alignItems: "center",
    gap: 5,
    borderWidth: 1,
    borderColor: COLORS.border,
    borderRadius: RADII.md,
    paddingHorizontal: SPACING.md,
    paddingVertical: 6,
  },
  shareText: { fontSize: 12, fontWeight: "600", color: COLORS.navy },
  reportBtn: {
    flexDirection: "row",
    alignItems: "center",
    gap: 5,
    backgroundColor: COLORS.emerald,
    borderRadius: RADII.md,
    paddingHorizontal: SPACING.md,
    paddingVertical: 6,
  },
  reportText: { fontSize: 12, fontWeight: "600", color: COLORS.white },
  sectionTitle: { fontSize: 15, fontWeight: "700", color: COLORS.navy },
  finGrid: { gap: 8 },
  finTile: {
    backgroundColor: COLORS.bg,
    borderRadius: RADII.md,
    padding: SPACING.sm,
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "center",
    gap: 8,
  },
  finLabel: { fontSize: 12, color: COLORS.textSubtle, flex: 1 },
  finValue: { fontSize: 13, fontWeight: "700", color: COLORS.text },
  timelineItem: {
    borderLeftWidth: 2,
    borderLeftColor: COLORS.emerald,
    paddingLeft: 10,
    gap: 4,
    marginBottom: 8,
  },
  timelineTitle: { fontSize: 13, fontWeight: "600", color: COLORS.text },
  metaDate: { fontSize: 11, color: COLORS.textSubtle },
  linkText: { fontSize: 12, color: COLORS.emerald, textDecorationLine: "underline" },
  muted: { fontSize: 12, color: COLORS.textSubtle },
  obsItem: {
    backgroundColor: COLORS.bg,
    borderRadius: RADII.md,
    padding: SPACING.sm,
    gap: 4,
  },
  obsTitle: { fontSize: 13, fontWeight: "700", color: COLORS.text },
});
