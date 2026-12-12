import React from "react";
import { Linking, Pressable, StyleSheet, Text, View } from "react-native";
import { Ionicons } from "@expo/vector-icons";
import { useRouter } from "expo-router";
import { Lang, FeedItem } from "../lib/types";
import { COLORS, RADII, SPACING } from "../lib/theme";
import { Badge } from "./CivicBadges";

export function FeedCard({
  item,
  lang,
  t,
}: {
  item: FeedItem;
  lang: Lang;
  t: Record<string, string>;
}) {
  const router = useRouter();
  const displayTitle = lang === "hi" && item.title_hi ? item.title_hi : item.title;

  function openDetail() {
    if (item.item_type === "PROJECT") {
      router.push(`/projects/${item.id}`);
    } else if (item.item_type === "SCHEME") {
      router.push(`/schemes/${item.id}`);
    } else if (item.item_type === "NOTICE") {
      router.push("/notices");
    } else if (item.item_type === "TENDER") {
      router.push("/tenders");
    }
  }

  return (
    <Pressable onPress={openDetail} style={styles.card}>
      <View style={styles.row}>
        <Badge label={item.item_type} tone="navy" />
        <Badge label={t.officialRecord} tone="emerald" />
        <Badge label={item.status} tone="slate" />
        <Text style={styles.date}>{item.date?.slice(0, 10)}</Text>
      </View>

      <Text style={styles.title}>{displayTitle}</Text>
      {item.summary ? (
        <Text style={styles.summary} numberOfLines={3}>
          {item.summary}
        </Text>
      ) : null}

      <View style={styles.footer}>
        <Text style={styles.dept} numberOfLines={1}>
          {item.department || (lang === "hi" ? "संबंधित विभाग" : "Official Department")}
        </Text>
        {item.source_url ? (
          <Pressable
            onPress={() => Linking.openURL(item.source_url!)}
            style={styles.sourceBtn}
            hitSlop={8}
          >
            <Text style={styles.sourceText}>{t.sourceLabel}</Text>
            <Ionicons name="open-outline" size={13} color={COLORS.emerald} />
          </Pressable>
        ) : null}
      </View>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  card: {
    backgroundColor: COLORS.card,
    borderRadius: RADII.lg,
    borderWidth: 1,
    borderColor: COLORS.border,
    padding: SPACING.md,
    gap: 8,
  },
  row: {
    flexDirection: "row",
    flexWrap: "wrap",
    alignItems: "center",
    gap: 6,
  },
  date: {
    fontSize: 11,
    color: COLORS.textSubtle,
    marginLeft: "auto",
  },
  title: {
    fontSize: 15,
    fontWeight: "700",
    color: COLORS.text,
    lineHeight: 21,
  },
  summary: {
    fontSize: 13,
    color: COLORS.textMuted,
    lineHeight: 19,
  },
  footer: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    gap: 8,
    paddingTop: 4,
    borderTopWidth: StyleSheet.hairlineWidth,
    borderTopColor: COLORS.border,
  },
  dept: {
    flex: 1,
    fontSize: 12,
    color: COLORS.textSubtle,
  },
  sourceBtn: {
    flexDirection: "row",
    alignItems: "center",
    gap: 4,
  },
  sourceText: {
    fontSize: 12,
    fontWeight: "600",
    color: COLORS.emerald,
  },
});
