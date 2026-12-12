import React from "react";
import { StyleSheet, Text, View } from "react-native";
import { COLORS, RADII, SPACING } from "../lib/theme";

export function Badge({
  label,
  tone = "navy",
}: {
  label: string;
  tone?: "navy" | "emerald" | "amber" | "slate" | "red";
}) {
  const palette = {
    navy: { bg: COLORS.navy, fg: COLORS.white },
    emerald: { bg: COLORS.emeraldSoft, fg: COLORS.emerald },
    amber: { bg: COLORS.amberSoft, fg: COLORS.amber },
    slate: { bg: "#F1F5F9", fg: COLORS.textMuted },
    red: { bg: COLORS.redSoft, fg: COLORS.red },
  }[tone];

  return (
    <View style={[styles.badge, { backgroundColor: palette.bg }]}>
      <Text style={[styles.badgeText, { color: palette.fg }]} numberOfLines={1}>
        {label}
      </Text>
    </View>
  );
}

export function DisclaimerBanner({ text }: { text: string }) {
  return (
    <View style={styles.disclaimer}>
      <Text style={styles.disclaimerText}>{text}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  badge: {
    borderRadius: RADII.sm,
    paddingHorizontal: SPACING.sm,
    paddingVertical: 3,
    alignSelf: "flex-start",
  },
  badgeText: {
    fontSize: 11,
    fontWeight: "600",
  },
  disclaimer: {
    backgroundColor: COLORS.amberSoft,
    borderColor: COLORS.amberBorder,
    borderWidth: 1,
    borderRadius: RADII.md,
    paddingHorizontal: SPACING.md,
    paddingVertical: SPACING.sm,
  },
  disclaimerText: {
    fontSize: 12,
    lineHeight: 17,
    color: "#78350F",
  },
});
