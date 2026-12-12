import React, { useState } from "react";
import {
  Alert,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  View,
} from "react-native";
import { Ionicons } from "@expo/vector-icons";
import { useLocalSearchParams } from "expo-router";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { EmptyView, LoadingView } from "../../../src/components/EmptyState";
import { useAppContext } from "../../../src/context/AppContext";
import { apiGet, apiPost } from "../../../src/lib/api";
import { COLORS, RADII, SPACING } from "../../../src/lib/theme";
import { PostComment } from "../../../src/lib/types";

export default function PostDiscussionScreen() {
  const { postId } = useLocalSearchParams<{ postId: string }>();
  const { authToken, lang, t } = useAppContext();
  const qc = useQueryClient();
  const [reply, setReply] = useState("");
  const [reactionCount, setReactionCount] = useState<number | null>(null);

  const commentsQuery = useQuery({
    queryKey: ["post-comments", postId],
    queryFn: () => apiGet<PostComment[]>(`/posts/${postId}/comments`),
    enabled: Boolean(postId),
  });

  const reactMutation = useMutation({
    mutationFn: () =>
      apiPost<{ active: boolean; reactions_count: number }>(
        `/posts/${postId}/reactions`,
        { reaction_type: "UPVOTE" },
        authToken
      ),
    onSuccess: (res) => setReactionCount(res.reactions_count),
    onError: (err: Error) => Alert.alert("Error", err.message),
  });

  const commentMutation = useMutation({
    mutationFn: () =>
      apiPost(`/posts/${postId}/comments`, { body: reply.trim() }, authToken),
    onSuccess: () => {
      setReply("");
      qc.invalidateQueries({ queryKey: ["post-comments", postId] });
    },
    onError: (err: Error) => Alert.alert("Error", err.message),
  });

  const reportMutation = useMutation({
    mutationFn: (reason:string) =>
      apiPost(
        `/posts/${postId}/report`,
        { reason_category: reason, details: "Flagged via mobile app" },
        authToken
      ),
    onSuccess: () =>
      Alert.alert(
        t.brand,
        lang === "hi" ? "रिपोर्ट समीक्षा के लिए दर्ज की गई।" : "Report submitted for moderation."
      ),
    onError: (err: Error) => Alert.alert("Error", err.message),
  });

  return (
    <ScrollView style={styles.container} contentContainerStyle={styles.content}>
      <View style={styles.actionsRow}>
        <Pressable
          onPress={() => {
            if (!authToken) {
              Alert.alert(t.brand, t.signInRequired);
              return;
            }
            reactMutation.mutate();
          }}
          style={styles.actionBtn}
        >
          <Ionicons name="thumbs-up-outline" size={16} color={COLORS.emerald} />
          <Text style={styles.actionText}>
            {lang === "hi" ? "समर्थन" : "Upvote"}
            {reactionCount !== null ? ` (${reactionCount})` : ""}
          </Text>
        </Pressable>

        <Pressable
          onPress={() => {
            if (!authToken) {
              Alert.alert(t.brand, t.signInRequired);
              return;
            }
            Alert.alert(lang==="hi"?"रिपोर्ट का कारण":"Report reason",undefined,[
              {text:lang==="hi"?"स्पैम":"Spam",onPress:()=>reportMutation.mutate("SPAM")},
              {text:lang==="hi"?"भ्रामक जानकारी":"Misleading information",onPress:()=>reportMutation.mutate("MISINFORMATION")},
              {text:lang==="hi"?"रद्द करें":"Cancel",style:"cancel"},
            ]);
          }}
          style={styles.actionBtn}
        >
          <Ionicons name="flag-outline" size={16} color={COLORS.red} />
          <Text style={[styles.actionText, { color: COLORS.red }]}>
            {lang === "hi" ? "रिपोर्ट करें" : "Report"}
          </Text>
        </Pressable>
      </View>

      <View style={styles.card}>
        <Text style={styles.sectionTitle}>
          {lang === "hi" ? "टिप्पणी जोड़ें" : "Add a Reply"}
        </Text>
        <TextInput
          value={reply}
          onChangeText={setReply}
          placeholder={lang === "hi" ? "अपनी टिप्पणी लिखें..." : "Write a respectful civic reply..."}
          multiline
          style={styles.input}
        />
        <Pressable
          onPress={() => {
            if (!authToken) {
              Alert.alert(t.brand, t.signInRequired);
              return;
            }
            commentMutation.mutate();
          }}
          disabled={commentMutation.isPending || !reply.trim()}
          style={styles.submitBtn}
        >
          <Text style={styles.submitText}>{t.submit}</Text>
        </Pressable>
      </View>

      <View style={styles.card}>
        <Text style={styles.sectionTitle}>
          {lang === "hi" ? "टिप्पणियाँ" : "Comments"} ({commentsQuery.data?.length || 0})
        </Text>
        {commentsQuery.isLoading ? (
          <LoadingView label={t.loading} />
        ) : commentsQuery.data && commentsQuery.data.length > 0 ? (
          commentsQuery.data.map((cm) => (
            <View key={cm.id} style={styles.commentItem}>
              <View style={styles.commentHead}>
                <Text style={styles.author}>{cm.author_name}</Text>
                <Text style={styles.date}>{cm.created_at.slice(0, 10)}</Text>
              </View>
              <Text style={styles.commentBody}>{cm.body}</Text>
            </View>
          ))
        ) : (
          <EmptyView title={lang === "hi" ? "अभी कोई टिप्पणी नहीं" : "No comments yet"} />
        )}
      </View>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: COLORS.bg },
  content: { padding: SPACING.md, gap: SPACING.md, paddingBottom: 32 },
  actionsRow: { flexDirection: "row", gap: 10 },
  actionBtn: {
    flexDirection: "row",
    alignItems: "center",
    gap: 6,
    backgroundColor: COLORS.white,
    borderWidth: 1,
    borderColor: COLORS.border,
    borderRadius: RADII.md,
    paddingHorizontal: 14,
    paddingVertical: 8,
  },
  actionText: { fontSize: 13, fontWeight: "700", color: COLORS.navy },
  card: {
    backgroundColor: COLORS.white,
    borderRadius: RADII.lg,
    borderWidth: 1,
    borderColor: COLORS.border,
    padding: SPACING.md,
    gap: 10,
  },
  sectionTitle: { fontSize: 15, fontWeight: "700", color: COLORS.navy },
  input: {
    borderWidth: 1,
    borderColor: COLORS.border,
    borderRadius: RADII.md,
    padding: SPACING.md,
    minHeight: 70,
    textAlignVertical: "top",
    fontSize: 14,
  },
  submitBtn: {
    backgroundColor: COLORS.emerald,
    borderRadius: RADII.md,
    paddingVertical: 10,
    alignItems: "center",
  },
  submitText: { color: COLORS.white, fontSize: 14, fontWeight: "700" },
  commentItem: {
    borderTopWidth: StyleSheet.hairlineWidth,
    borderTopColor: COLORS.border,
    paddingTop: 8,
    gap: 4,
  },
  commentHead: { flexDirection: "row", justifyContent: "space-between" },
  author: { fontSize: 12, fontWeight: "700", color: COLORS.navy },
  date: { fontSize: 11, color: COLORS.textSubtle },
  commentBody: { fontSize: 13, color: COLORS.text, lineHeight: 19 },
});
