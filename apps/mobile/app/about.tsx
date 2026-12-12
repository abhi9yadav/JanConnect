import React from "react";
import { ScrollView, StyleSheet, Text, View } from "react-native";
import { useQuery } from "@tanstack/react-query";
import { DisclaimerBanner } from "../src/components/CivicBadges";
import { useAppContext } from "../src/context/AppContext";
import { apiGet } from "../src/lib/api";
import { COLORS, RADII, SPACING } from "../src/lib/theme";
import { AnalyticsSummary } from "../src/lib/types";

export default function AboutScreen() {
  const { lang, t } = useAppContext();

  const statsQuery = useQuery({
    queryKey: ["analytics-summary"],
    queryFn: () => apiGet<AnalyticsSummary>("/analytics/summary"),
  });

  const s = statsQuery.data;

  return (
    <ScrollView style={styles.container} contentContainerStyle={styles.content}>
      <DisclaimerBanner text={t.disclaimerShort} />

      <View style={styles.card}>
        <Text style={styles.title}>{t.brand}</Text>
        <Text style={styles.body}>{t.tagline}</Text>
        <Text style={styles.body}>
          {lang === "hi"
            ? "जनकनेक्ट प्रत्येक आधिकारिक परियोजना, सूचना, निविदा और योजना को मूल सरकारी स्रोत और तिथि के साथ दिखाता है। अपूर्ण वित्तीय या स्थिति डेटा कभी अनुमान से नहीं भरा जाता।"
            : "JanConnect preserves provenance for every published official project, notice, tender, and scheme with source links and dates. Missing financial or status values are explicitly shown as unavailable."}
        </Text>
      </View>

      {s ? (
        <View style={styles.card}>
          <Text style={styles.sectionTitle}>
            {lang === "hi" ? "सार्वजनिक डेटा सारांश" : "Published Platform Summary"}
          </Text>
          <Text style={styles.statLine}>
            {lang === "hi" ? "भौगोलिक इकाइयाँ:" : "Geographic Entities:"} {s.geography_entities}
          </Text>
          <Text style={styles.statLine}>
            {lang === "hi" ? "प्रकाशित विकास कार्य:" : "Published Projects:"} {s.published_projects}
          </Text>
          <Text style={styles.statLine}>
            {lang === "hi" ? "प्रकाशित सूचनाएँ:" : "Published Notices:"} {s.published_notices}
          </Text>
          <Text style={styles.statLine}>
            {lang === "hi" ? "प्रकाशित निविदाएँ:" : "Published Tenders:"} {s.published_tenders}
          </Text>
          <Text style={styles.statLine}>
            {lang === "hi" ? "डिजिटल चौपाल:" : "Communities:"} {s.communities}
          </Text>
        </View>
      ) : null}

      <View style={styles.card}>
        <Text style={styles.sectionTitle}>
          {lang === "hi" ? "गोपनीयता एवं तटस्थता" : "Privacy & Neutrality"}
        </Text>
        <Text style={styles.body}>
          {lang === "hi"
            ? "• नागरिक रिपोर्ट और चौपाल पोस्ट में फ़ोन/ईमेल जैसी निजी जानकारी स्वतः फ़िल्टर की जाती है।\n• आप प्रोफ़ाइल से कभी भी अपना खाता हटा सकते हैं।\n• कोई राजनीतिक प्रचार या उम्मीदवार रैंकिंग नहीं की जाती।"
            : "• Personal phone numbers and emails are automatically scrubbed from public community posts and reports.\n• You can delete and anonymize your account anytime from Profile.\n• Strictly non-partisan: no political profiling or candidate rankings."}
        </Text>
      </View>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: COLORS.bg },
  content: { padding: SPACING.md, gap: SPACING.md, paddingBottom: 32 },
  card: {
    backgroundColor: COLORS.white,
    borderRadius: RADII.lg,
    borderWidth: 1,
    borderColor: COLORS.border,
    padding: SPACING.md,
    gap: 8,
  },
  title: { fontSize: 18, fontWeight: "700", color: COLORS.navy },
  sectionTitle: { fontSize: 15, fontWeight: "700", color: COLORS.navy },
  body: { fontSize: 13, color: COLORS.textMuted, lineHeight: 20 },
  statLine: { fontSize: 13, color: COLORS.text, fontWeight: "600" },
});
