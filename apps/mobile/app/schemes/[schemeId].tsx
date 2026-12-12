import React from "react";
import { Linking, Pressable, ScrollView, StyleSheet, Text, View } from "react-native";
import { useLocalSearchParams } from "expo-router";
import { useQuery } from "@tanstack/react-query";
import { BookmarkButton } from "../../src/components/BookmarkButton";
import { Badge, DisclaimerBanner } from "../../src/components/CivicBadges";
import { EmptyView, LoadingView } from "../../src/components/EmptyState";
import { useAppContext } from "../../src/context/AppContext";
import { apiGet } from "../../src/lib/api";
import { COLORS, RADII, SPACING } from "../../src/lib/theme";
import { SchemeItem } from "../../src/lib/types";

export default function SchemeDetailScreen() {
  const { schemeId } = useLocalSearchParams<{ schemeId: string }>();
  const { lang, t } = useAppContext();

  const query = useQuery({
    queryKey: ["scheme", schemeId],
    queryFn: () => apiGet<SchemeItem>(`/schemes/${schemeId}`),
    enabled: Boolean(schemeId),
  });

  if (query.isLoading) return <LoadingView label={t.loading} />;
  if (query.isError || !query.data) {
    return (
      <View style={styles.pad}>
        <EmptyView title={lang === "hi" ? "योजना नहीं मिली" : "Published scheme not found"} />
      </View>
    );
  }

  const s = query.data;

  return (
    <ScrollView style={styles.container} contentContainerStyle={styles.content}>
      <DisclaimerBanner text={s.disclaimer || t.schemeDisclaimer} />

      <View style={styles.card}>
        <View style={styles.badges}>
          <Badge label={s.category} tone="navy" />
          <Badge label={t.officialRecord} tone="emerald" />
        </View>
        <Text style={styles.title}>{lang === "hi" && s.name_hi ? s.name_hi : s.name}</Text>
        <Text style={styles.desc}>
          {(lang === "hi" && s.summary_hi ? s.summary_hi : s.summary) || t.notAvailable}
        </Text>
        <Text style={styles.meta}>
          {lang === "hi" ? "विभाग:" : "Department:"} {s.department || t.notAvailable}
        </Text>

        <View style={styles.actions}>
          <BookmarkButton targetType="SCHEME" targetId={s.id} />
          {s.official_application_url ? (
            <Pressable
              onPress={() => Linking.openURL(s.official_application_url!)}
              style={styles.applyBtn}
            >
              <Text style={styles.applyText}>
                {lang === "hi" ? "आधिकारिक आवेदन पोर्टल ↗" : "Official Application Portal ↗"}
              </Text>
            </Pressable>
          ) : null}
        </View>
      </View>

      <View style={styles.card}>
        <Text style={styles.sectionTitle}>{lang === "hi" ? "लाभ" : "Benefits"}</Text>
        <Text style={styles.desc}>{s.benefits_text || t.notAvailable}</Text>
      </View>

      <View style={styles.card}>
        <Text style={styles.sectionTitle}>
          {lang === "hi" ? "आवश्यक दस्तावेज़" : "Required Documents"}
        </Text>
        {s.required_documents && s.required_documents.length > 0 ? (
          s.required_documents.map((doc, i) => (
            <Text key={i} style={styles.desc}>• {doc}</Text>
          ))
        ) : (
          <Text style={styles.desc}>{t.notAvailable}</Text>
        )}
      </View>

      <View style={styles.card}>
        <Text style={styles.sectionTitle}>
          {lang === "hi" ? "पात्रता नियम" : "Eligibility Criteria"}
        </Text>
        {s.eligibility_rules && s.eligibility_rules.length > 0 ? (
          s.eligibility_rules.map((r, i) => (
            <Text key={i} style={styles.desc}>• {r.rule_key}: {r.description}</Text>
          ))
        ) : (
          <Text style={styles.desc}>{t.notAvailable}</Text>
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
    gap: 8,
  },
  badges: { flexDirection: "row", gap: 6 },
  title: { fontSize: 18, fontWeight: "700", color: COLORS.navy },
  desc: { fontSize: 13, color: COLORS.textMuted, lineHeight: 19 },
  meta: { fontSize: 12, color: COLORS.textSubtle },
  actions: { flexDirection: "row", flexWrap: "wrap", gap: 8, paddingTop: 4 },
  applyBtn: {
    backgroundColor: COLORS.emerald,
    borderRadius: RADII.md,
    paddingHorizontal: 12,
    paddingVertical: 7,
  },
  applyText: { color: COLORS.white, fontSize: 12, fontWeight: "700" },
  sectionTitle: { fontSize: 15, fontWeight: "700", color: COLORS.navy },
});
