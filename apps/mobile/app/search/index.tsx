import React, { useState } from "react";
import { Pressable, ScrollView, StyleSheet, Text, TextInput, View } from "react-native";
import { Ionicons } from "@expo/vector-icons";
import { useRouter } from "expo-router";
import { useQuery } from "@tanstack/react-query";
import { EmptyView, LoadingView } from "../../src/components/EmptyState";
import { useAppContext } from "../../src/context/AppContext";
import { apiGet } from "../../src/lib/api";
import { COLORS, RADII, SPACING } from "../../src/lib/theme";
import { SearchResponse } from "../../src/lib/types";

export default function SearchScreen() {
  const { lang, t } = useAppContext();
  const router = useRouter();
  const [queryText, setQueryText] = useState("");
  const trimmed = queryText.trim();

  const searchQuery = useQuery({
    queryKey: ["unified-search", trimmed],
    queryFn: () => apiGet<SearchResponse>(`/search?q=${encodeURIComponent(trimmed)}`),
    enabled: trimmed.length >= 2,
  });

  const data = searchQuery.data;

  return (
    <ScrollView style={styles.container} contentContainerStyle={styles.content}>
      <View style={styles.searchBox}>
        <Ionicons name="search" size={18} color={COLORS.textSubtle} />
        <TextInput
          value={queryText}
          onChangeText={setQueryText}
          autoFocus
          placeholder={t.searchPlaceholder}
          placeholderTextColor={COLORS.textSubtle}
          style={styles.searchInput}
        />
      </View>

      {trimmed.length < 2 ? (
        <EmptyView
          title={lang === "hi" ? "कम से कम 2 अक्षर लिखें" : "Enter at least 2 characters"}
          subtitle={
            lang === "hi"
              ? "जिला, ब्लॉक, गाँव, परियोजना, सूचना या योजना खोजें।"
              : "Search geography, projects, notices, tenders, or schemes."
          }
        />
      ) : searchQuery.isLoading ? (
        <LoadingView label={t.loading} />
      ) : data ? (
        <View style={styles.sections}>
          {data.geography.length > 0 ? (
            <View style={styles.card}>
              <Text style={styles.secTitle}>{t.tabExplore}</Text>
              {data.geography.map((g) => (
                <Pressable key={g.id} onPress={() => router.push(`/area/${g.id}`)} style={styles.row}>
                  <Text style={styles.rowText}>
                    {lang === "hi" && g.name_hi ? g.name_hi : g.name_en} ({g.entity_type})
                  </Text>
                </Pressable>
              ))}
            </View>
          ) : null}

          {data.projects.length > 0 ? (
            <View style={styles.card}>
              <Text style={styles.secTitle}>{t.projects}</Text>
              {data.projects.map((p) => (
                <Pressable key={p.id} onPress={() => router.push(`/projects/${p.id}`)} style={styles.row}>
                  <Text style={styles.rowText}>{p.project_name}</Text>
                </Pressable>
              ))}
            </View>
          ) : null}

          {data.notices.length > 0 ? (
            <View style={styles.card}>
              <Text style={styles.secTitle}>{t.notices}</Text>
              {data.notices.map((n) => (
                <Pressable key={n.id} onPress={() => router.push("/notices")} style={styles.row}>
                  <Text style={styles.rowText}>{n.title}</Text>
                </Pressable>
              ))}
            </View>
          ) : null}

          {data.tenders.length > 0 ? (
            <View style={styles.card}>
              <Text style={styles.secTitle}>{t.tenders}</Text>
              {data.tenders.map((td) => (
                <Pressable key={td.id} onPress={() => router.push("/tenders")} style={styles.row}>
                  <Text style={styles.rowText}>{td.title}</Text>
                </Pressable>
              ))}
            </View>
          ) : null}

          {data.schemes.length > 0 ? (
            <View style={styles.card}>
              <Text style={styles.secTitle}>{t.schemes}</Text>
              {data.schemes.map((s) => (
                <Pressable key={s.id} onPress={() => router.push(`/schemes/${s.id}`)} style={styles.row}>
                  <Text style={styles.rowText}>{s.name}</Text>
                </Pressable>
              ))}
            </View>
          ) : null}

          {data.geography.length === 0 &&
          data.projects.length === 0 &&
          data.notices.length === 0 &&
          data.tenders.length === 0 &&
          data.schemes.length === 0 ? (
            <EmptyView title={lang === "hi" ? "कोई परिणाम नहीं मिला" : "No results found"} />
          ) : null}
        </View>
      ) : null}
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: COLORS.bg },
  content: { padding: SPACING.md, gap: SPACING.md, paddingBottom: 32 },
  searchBox: {
    flexDirection: "row",
    alignItems: "center",
    gap: 8,
    backgroundColor: COLORS.white,
    borderWidth: 1,
    borderColor: COLORS.border,
    borderRadius: RADII.md,
    paddingHorizontal: SPACING.md,
    paddingVertical: 9,
  },
  searchInput: { flex: 1, fontSize: 14, color: COLORS.text },
  sections: { gap: SPACING.md },
  card: {
    backgroundColor: COLORS.white,
    borderRadius: RADII.lg,
    borderWidth: 1,
    borderColor: COLORS.border,
    padding: SPACING.md,
    gap: 6,
  },
  secTitle: { fontSize: 14, fontWeight: "700", color: COLORS.navy },
  row: {
    paddingVertical: 8,
    borderTopWidth: StyleSheet.hairlineWidth,
    borderTopColor: COLORS.border,
  },
  rowText: { fontSize: 13, color: COLORS.text, fontWeight: "500" },
});
