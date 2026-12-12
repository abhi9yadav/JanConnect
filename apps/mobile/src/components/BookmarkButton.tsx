import React from "react";
import { Alert, Pressable, StyleSheet, Text } from "react-native";
import { Ionicons } from "@expo/vector-icons";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useAppContext } from "../context/AppContext";
import { apiDelete, apiGet, apiPost } from "../lib/api";
import { COLORS, RADII, SPACING } from "../lib/theme";

interface BookmarkRow {
  id: string;
  target_type: string;
  target_id: string;
}

export function BookmarkButton({
  targetType,
  targetId,
}: {
  targetType: "PROJECT" | "NOTICE" | "TENDER" | "SCHEME" | "COMMUNITY" | "AREA";
  targetId: string;
}) {
  const { authToken, lang, t } = useAppContext();
  const qc = useQueryClient();

  const bookmarksQuery = useQuery({
    queryKey: ["bookmarks", authToken],
    queryFn: () => apiGet<BookmarkRow[]>("/bookmarks", authToken),
    enabled: Boolean(authToken),
  });

  const isSaved = Boolean(
    bookmarksQuery.data?.some(
      (b) => b.target_type === targetType && b.target_id === targetId
    )
  );

  const toggleMutation = useMutation({
    mutationFn: async () => {
      if (isSaved) {
        return apiDelete(`/bookmarks/${targetType}/${targetId}`, authToken);
      }
      return apiPost("/bookmarks", { target_type: targetType, target_id: targetId }, authToken);
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["bookmarks", authToken] });
    },
    onError: (err: Error) => {
      Alert.alert("Error", err.message);
    },
  });

  function handlePress() {
    if (!authToken) {
      Alert.alert(t.brand, t.signInRequired);
      return;
    }
    toggleMutation.mutate();
  }

  return (
    <Pressable
      onPress={handlePress}
      style={[styles.btn, isSaved ? styles.btnSaved : undefined]}
      disabled={toggleMutation.isPending}
    >
      <Ionicons
        name={isSaved ? "bookmark" : "bookmark-outline"}
        size={15}
        color={isSaved ? COLORS.emerald : COLORS.navy}
      />
      <Text style={[styles.text, isSaved ? styles.textSaved : undefined]}>
        {isSaved
          ? lang === "hi"
            ? "सहेजा गया"
            : "Saved"
          : lang === "hi"
            ? "सहेजें"
            : "Save"}
      </Text>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  btn: {
    flexDirection: "row",
    alignItems: "center",
    gap: 5,
    borderWidth: 1,
    borderColor: COLORS.border,
    borderRadius: RADII.md,
    paddingHorizontal: SPACING.md,
    paddingVertical: 6,
    backgroundColor: COLORS.white,
  },
  btnSaved: {
    borderColor: COLORS.emeraldBorder,
    backgroundColor: COLORS.emeraldSoft,
  },
  text: {
    fontSize: 12,
    fontWeight: "600",
    color: COLORS.navy,
  },
  textSaved: {
    color: COLORS.emerald,
  },
});
