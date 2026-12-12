import React, { useState } from "react";
import {
  Alert,
  FlatList,
  Pressable,
  RefreshControl,
  StyleSheet,
  Text,
  TextInput,
  View,
} from "react-native";
import { Ionicons } from "@expo/vector-icons";
import { useLocalSearchParams, useRouter } from "expo-router";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Badge, DisclaimerBanner } from "../../src/components/CivicBadges";
import { EmptyView, LoadingView } from "../../src/components/EmptyState";
import { useAppContext } from "../../src/context/AppContext";
import { apiGet, apiPost } from "../../src/lib/api";
import { COLORS, RADII, SPACING } from "../../src/lib/theme";
import { CommunityItem, CommunityPost, PollItem } from "../../src/lib/types";

export default function CommunityDetailScreen() {
  const { communityId } = useLocalSearchParams<{ communityId: string }>();
  const { authToken, lang, t } = useAppContext();
  const router = useRouter();
  const qc = useQueryClient();

  const [tab, setTab] = useState<"POSTS" | "POLLS">("POSTS");
  const [showComposer, setShowComposer] = useState(false);
  const [postType, setPostType] = useState<"DISCUSSION" | "QUESTION">("DISCUSSION");
  const [title, setTitle] = useState("");
  const [body, setBody] = useState("");

  const commQuery = useQuery({
    queryKey: ["community", communityId],
    queryFn: () => apiGet<CommunityItem>(`/communities/${communityId}`),
    enabled: Boolean(communityId),
  });

  const postsQuery = useQuery({
    queryKey: ["community-posts", communityId],
    queryFn: () => apiGet<CommunityPost[]>(`/communities/${communityId}/posts`),
    enabled: Boolean(communityId),
  });

  const pollsQuery = useQuery({
    queryKey: ["community-polls", communityId],
    queryFn: () => apiGet<PollItem[]>(`/communities/${communityId}/polls`),
    enabled: Boolean(communityId),
  });

  const joinMutation = useMutation({
    mutationFn: () => apiPost<{ joined: boolean }>(`/communities/${communityId}/join`, {}, authToken),
    onSuccess: (res) => {
      qc.invalidateQueries({ queryKey: ["community", communityId] });
      Alert.alert(
        t.brand,
        res.joined
          ? lang === "hi"
            ? "आप चौपाल से जुड़ गए हैं।"
            : "Joined community."
          : lang === "hi"
            ? "आपने चौपाल छोड़ दी।"
            : "Left community."
      );
    },
    onError: (err: Error) => Alert.alert("Error", err.message),
  });

  const createPostMutation = useMutation({
    mutationFn: () =>
      apiPost<{ id: string; moderation_status: string }>(
        `/communities/${communityId}/posts`,
        { post_type: postType, title: title.trim(), body: body.trim() },
        authToken
      ),
    onSuccess: (res) => {
      setTitle("");
      setBody("");
      setShowComposer(false);
      qc.invalidateQueries({ queryKey: ["community-posts", communityId] });
      if (res.moderation_status !== "PUBLISHED") {
        Alert.alert(
          t.brand,
          lang === "hi"
            ? "पोस्ट मॉडरेशन समीक्षा के लिए भेजी गई है।"
            : "Post submitted for moderation review."
        );
      }
    },
    onError: (err: Error) => Alert.alert("Error", err.message),
  });

  const voteMutation = useMutation({
    mutationFn: ({ pollId, optionIndex }: { pollId: string; optionIndex: number }) =>
      apiPost(`/polls/${pollId}/vote`, { option_index: optionIndex }, authToken),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["community-polls", communityId] }),
    onError: (err: Error) => Alert.alert("Error", err.message),
  });

  if (commQuery.isLoading) return <LoadingView label={t.loading} />;
  if (commQuery.isError || !commQuery.data) {
    return (
      <View style={styles.pad}>
        <EmptyView title={lang === "hi" ? "चौपाल नहीं मिली" : "Community not found"} />
      </View>
    );
  }

  const c = commQuery.data;

  return (
    <FlatList
      style={styles.container}
      contentContainerStyle={styles.content}
      data={tab === "POSTS" ? postsQuery.data || [] : []}
      keyExtractor={(p) => p.id}
      refreshControl={
        <RefreshControl
          refreshing={postsQuery.isRefetching || pollsQuery.isRefetching}
          onRefresh={() => {
            postsQuery.refetch();
            pollsQuery.refetch();
          }}
          tintColor={COLORS.emerald}
        />
      }
      ListHeaderComponent={
        <View style={styles.header}>
          <Pressable style={[styles.card,{backgroundColor:COLORS.emeraldSoft}]}
            onPress={()=>router.push({pathname:"/issues",params:{area:c.entity_id,name:lang==="hi"&&c.name_hi||c.name_en}})}>
            <Text style={{color:COLORS.emerald,fontWeight:"800",fontSize:17}}>{lang==="hi"?"स्थानीय समस्याएँ  →":"Local issues  →"}</Text>
            <Text style={{color:COLORS.textMuted}}>{lang==="hi"?"चर्चित समस्याएँ, शिकायत और प्रगति":"Trending reports, photos and progress"}</Text>
          </Pressable>
          <View style={styles.card}>
            <View style={styles.badges}>
              <Badge label={c.community_type} tone="navy" />
              <Badge label={t.citizenContent} tone="amber" />
            </View>
            <Text style={styles.title}>
              {lang === "hi" && c.name_hi ? c.name_hi : c.name_en}
            </Text>
            {c.description ? <Text style={styles.desc}>{c.description}</Text> : null}
            <Text style={styles.meta}>
              {c.member_count ?? 0} {lang === "hi" ? "सदस्य" : "members"} • {c.post_count ?? 0}{" "}
              {lang === "hi" ? "पोस्ट" : "posts"}
            </Text>

            <View style={styles.actionRow}>
              <Pressable
                onPress={() => {
                  if (!authToken) {
                    Alert.alert(t.brand, t.signInRequired);
                    return;
                  }
                  joinMutation.mutate();
                }}
                style={styles.primaryBtn}
              >
                <Text style={styles.primaryBtnText}>
                  {lang === "hi" ? "जुड़ें / छोड़ें" : "Join / Leave"}
                </Text>
              </Pressable>

              <Pressable
                onPress={() => {
                  if (!authToken) {
                    Alert.alert(t.brand, t.signInRequired);
                    return;
                  }
                  setShowComposer((v) => !v);
                }}
                style={styles.secondaryBtn}
              >
                <Text style={styles.secondaryBtnText}>
                  {lang === "hi" ? "नई चर्चा लिखें" : "New Post"}
                </Text>
              </Pressable>
            </View>
          </View>

          {showComposer ? (
            <View style={styles.card}>
              <View style={styles.badges}>
                {(["DISCUSSION", "QUESTION"] as const).map((pt) => (
                  <Pressable
                    key={pt}
                    onPress={() => setPostType(pt)}
                    style={[styles.tabBtn, postType === pt ? styles.tabBtnActive : undefined]}
                  >
                    <Text style={[styles.tabText, postType === pt ? styles.tabTextActive : undefined]}>
                      {pt}
                    </Text>
                  </Pressable>
                ))}
              </View>
              <TextInput
                value={title}
                onChangeText={setTitle}
                placeholder={lang === "hi" ? "शीर्षक लिखें" : "Post title"}
                style={styles.input}
              />
              <TextInput
                value={body}
                onChangeText={setBody}
                placeholder={lang === "hi" ? "अपना विचार या प्रश्न लिखें..." : "Write your discussion or question..."}
                multiline
                style={[styles.input, { minHeight: 80, textAlignVertical: "top" }]}
              />
              <Pressable
                onPress={() => createPostMutation.mutate()}
                disabled={createPostMutation.isPending || title.trim().length < 3 || body.trim().length < 3}
                style={styles.primaryBtn}
              >
                <Text style={styles.primaryBtnText}>{t.submit}</Text>
              </Pressable>
            </View>
          ) : null}

          <View style={styles.segmentRow}>
            <Pressable
              onPress={() => setTab("POSTS")}
              style={[styles.segmentBtn, tab === "POSTS" ? styles.segmentActive : undefined]}
            >
              <Text style={[styles.segmentText, tab === "POSTS" ? styles.segmentTextActive : undefined]}>
                {lang === "hi" ? "चर्चाएँ" : "Discussions"}
              </Text>
            </Pressable>
            <Pressable
              onPress={() => setTab("POLLS")}
              style={[styles.segmentBtn, tab === "POLLS" ? styles.segmentActive : undefined]}
            >
              <Text style={[styles.segmentText, tab === "POLLS" ? styles.segmentTextActive : undefined]}>
                {lang === "hi" ? "मतदान (Polls)" : "Polls"} ({pollsQuery.data?.length || 0})
              </Text>
            </Pressable>
          </View>

          {tab === "POLLS" ? (
            <View style={{ gap: 10 }}>
              <DisclaimerBanner
                text={
                  lang === "hi"
                    ? "मतदान परिणाम केवल जनकनेक्ट उपयोगकर्ता सहभागिता दर्शाते हैं, प्रतिनिधि सर्वेक्षण नहीं।"
                    : "Poll counts reflect JanConnect participant votes, not a representative scientific survey."
                }
              />
              {pollsQuery.data && pollsQuery.data.length > 0 ? (
                pollsQuery.data.map((pl) => (
                  <View key={pl.id} style={styles.card}>
                    <Text style={styles.postTitle}>{pl.question}</Text>
                    {pl.options.map((opt, idx) => (
                      <Pressable
                        key={`${pl.id}-${idx}`}
                        onPress={() => {
                          if (!authToken) {
                            Alert.alert(t.brand, t.signInRequired);
                            return;
                          }
                          voteMutation.mutate({ pollId: pl.id, optionIndex: idx });
                        }}
                        style={styles.pollOption}
                      >
                        <Text style={styles.pollOptText}>{opt}</Text>
                        <Text style={styles.pollCount}>{pl.vote_counts[idx] ?? 0}</Text>
                      </Pressable>
                    ))}
                    <Text style={styles.meta}>
                      {lang === "hi" ? "कुल मत:" : "Total votes:"} {pl.total_votes}
                    </Text>
                  </View>
                ))
              ) : (
                <EmptyView title={lang === "hi" ? "अभी कोई मतदान नहीं है" : "No polls yet"} />
              )}
            </View>
          ) : null}
        </View>
      }
      renderItem={({ item }) => (
        <Pressable onPress={() => router.push(`/community/post/${item.id}`)} style={styles.card}>
          <View style={styles.badges}>
            <Badge label={item.post_type} tone="navy" />
            <Text style={styles.meta}>{item.author_name}</Text>
          </View>
          <Text style={styles.postTitle}>{item.title}</Text>
          <Text style={styles.desc} numberOfLines={3}>
            {item.body}
          </Text>
          <View style={styles.postFooter}>
            <Text style={styles.meta}>
              <Ionicons name="thumbs-up-outline" size={12} /> {item.reactions_count} •{" "}
              <Ionicons name="chatbubble-outline" size={12} /> {item.comments_count}
            </Text>
            <Text style={styles.meta}>{item.created_at.slice(0, 10)}</Text>
          </View>
        </Pressable>
      )}
      ItemSeparatorComponent={() => <View style={{ height: 10 }} />}
      ListEmptyComponent={
        tab === "POSTS" ? (
          postsQuery.isLoading ? (
            <LoadingView label={t.loading} />
          ) : (
            <EmptyView
              title={lang === "hi" ? "अभी कोई चर्चा नहीं है" : "No posts yet"}
              subtitle={lang === "hi" ? "पहली चर्चा शुरू करें!" : "Start the first discussion!"}
            />
          )
        ) : undefined
      }
    />
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: COLORS.bg },
  content: { padding: SPACING.md, paddingBottom: 28 },
  pad: { padding: SPACING.md },
  header: { gap: SPACING.md, marginBottom: SPACING.md },
  card: {
    backgroundColor: COLORS.white,
    borderRadius: RADII.lg,
    borderWidth: 1,
    borderColor: COLORS.border,
    padding: SPACING.md,
    gap: 8,
  },
  badges: { flexDirection: "row", flexWrap: "wrap", gap: 6, alignItems: "center" },
  title: { fontSize: 18, fontWeight: "700", color: COLORS.navy },
  postTitle: { fontSize: 15, fontWeight: "700", color: COLORS.text },
  desc: { fontSize: 13, color: COLORS.textMuted, lineHeight: 19 },
  meta: { fontSize: 11, color: COLORS.textSubtle },
  actionRow: { flexDirection: "row", gap: 10, paddingTop: 4 },
  primaryBtn: {
    backgroundColor: COLORS.emerald,
    borderRadius: RADII.md,
    paddingHorizontal: 14,
    paddingVertical: 9,
    alignItems: "center",
  },
  primaryBtnText: { color: COLORS.white, fontSize: 13, fontWeight: "700" },
  secondaryBtn: {
    borderWidth: 1,
    borderColor: COLORS.border,
    borderRadius: RADII.md,
    paddingHorizontal: 14,
    paddingVertical: 9,
    alignItems: "center",
  },
  secondaryBtnText: { color: COLORS.navy, fontSize: 13, fontWeight: "600" },
  input: {
    borderWidth: 1,
    borderColor: COLORS.border,
    borderRadius: RADII.md,
    paddingHorizontal: SPACING.md,
    paddingVertical: 8,
    fontSize: 14,
    backgroundColor: COLORS.white,
  },
  tabBtn: {
    borderRadius: RADII.md,
    paddingHorizontal: 10,
    paddingVertical: 5,
    backgroundColor: "#F1F5F9",
  },
  tabBtnActive: { backgroundColor: COLORS.navy },
  tabText: { fontSize: 11, fontWeight: "700", color: COLORS.textMuted },
  tabTextActive: { color: COLORS.white },
  segmentRow: { flexDirection: "row", gap: 8 },
  segmentBtn: {
    flex: 1,
    backgroundColor: COLORS.white,
    borderWidth: 1,
    borderColor: COLORS.border,
    borderRadius: RADII.md,
    paddingVertical: 9,
    alignItems: "center",
  },
  segmentActive: { backgroundColor: COLORS.navy, borderColor: COLORS.navy },
  segmentText: { fontSize: 13, fontWeight: "700", color: COLORS.textMuted },
  segmentTextActive: { color: COLORS.white },
  pollOption: {
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "center",
    backgroundColor: COLORS.bg,
    borderWidth: 1,
    borderColor: COLORS.border,
    borderRadius: RADII.md,
    paddingHorizontal: 12,
    paddingVertical: 9,
  },
  pollOptText: { fontSize: 13, fontWeight: "600", color: COLORS.text, flex: 1 },
  pollCount: { fontSize: 13, fontWeight: "700", color: COLORS.emerald },
  postFooter: { flexDirection: "row", justifyContent: "space-between" },
});
