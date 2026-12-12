import React from "react";
import { connectPush, disconnectPush } from "../../src/lib/push";
import { useRouter } from "expo-router";
import { Alert, FlatList, Pressable, RefreshControl, StyleSheet, Switch, Text, View } from "react-native";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Badge } from "../../src/components/CivicBadges";
import { EmptyView, LoadingView } from "../../src/components/EmptyState";
import { useAppContext } from "../../src/context/AppContext";
import { apiGet, apiPost, apiPut } from "../../src/lib/api";
import { COLORS, RADII, SPACING } from "../../src/lib/theme";
import { NotificationItem } from "../../src/lib/types";

interface PrefRow {
  category: string;
  in_app_enabled: boolean;
  push_enabled: boolean;
}

export default function NotificationsScreen() {
  const { authToken, lang, t } = useAppContext();
  const qc = useQueryClient();
  const router=useRouter();
  const hi=lang==="hi";

  const notifQuery = useQuery({
    queryKey: ["notifications", authToken],
    refetchInterval: 20000,
    queryFn: () => apiGet<NotificationItem[]>("/notifications", authToken),
    enabled: Boolean(authToken),
  });

  const prefsQuery = useQuery({
    queryKey: ["notification-prefs", authToken],
    queryFn: () => apiGet<PrefRow[]>("/notifications/preferences", authToken),
    enabled: Boolean(authToken),
  });

  const readMutation = useMutation({
    mutationFn: (id: string) => apiPost(`/notifications/${id}/read`, {}, authToken),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["notifications", authToken] }),
  });

  const prefMutation = useMutation({
    mutationFn: async (pref: PrefRow) => {
      if(pref.push_enabled)await connectPush(authToken,hi);
      await apiPut("/notifications/preferences", pref, authToken);
      if(!pref.push_enabled && !prefsQuery.data?.some(p=>p.category!==pref.category && p.push_enabled))await disconnectPush(authToken);
    },
    onError:(err)=>Alert.alert(t.alerts,err.message),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["notification-prefs", authToken] }),
  });

  if (!authToken) {
    return (
      <View style={styles.pad}>
        <EmptyView title={t.alerts} subtitle={t.signInRequired} />
      </View>
    );
  }

  return (
    <FlatList
      style={styles.container}
      contentContainerStyle={styles.content}
      data={notifQuery.data || []}
      keyExtractor={(n) => n.id}
      refreshControl={
        <RefreshControl
          refreshing={notifQuery.isRefetching}
          onRefresh={() => { void notifQuery.refetch(); }}
          tintColor={COLORS.emerald}
        />
      }
      renderItem={({ item }) => (
        <Pressable
          onPress={() => {
            if(!item.is_read)readMutation.mutate(item.id);
            if(item.link_url?.startsWith("/issues?"))router.push(item.link_url as never);
            if(item.link_url?.startsWith("/community/"))router.push(item.link_url.replace("/discussion","") as never);
          }}
          style={[styles.card, !item.is_read ? styles.unread : undefined]}
        >
          <View style={styles.row}>
            <Badge label={item.category} tone="navy" />
            {!item.is_read ? <Badge label={lang === "hi" ? "नया" : "NEW"} tone="emerald" /> : null}
          </View>
          <Text style={styles.title}>{item.title}</Text>
          <Text style={styles.body}>{item.body}</Text>
          <Text style={styles.date}>{item.created_at.slice(0, 10)}</Text>
        </Pressable>
      )}
      ItemSeparatorComponent={() => <View style={{ height: 10 }} />}
      ListFooterComponent={
        prefsQuery.data && prefsQuery.data.length > 0 ? (
          <View style={[styles.card, { marginTop: 16 }]}>
            <Text style={styles.sectionTitle}>
              {lang === "hi" ? "अलर्ट प्राथमिकताएँ" : "Notification Preferences"}
            </Text>
            <Text style={styles.body}>{hi?"पुश के लिए डेवलपमेंट बिल्ड चाहिए। Expo Go में ऐप के अंदर सूचनाएँ देखें।":"Push requires a development build. Expo Go displays in-app alerts."}</Text>
            {prefsQuery.data.filter(p=>["COMMUNITY_REPLY","ISSUE_UPDATE"].includes(p.category)).map(pr=>(
              <View key={"push"+pr.category} style={styles.prefRow}>
                <Text style={styles.prefLabel}>{pr.category==="ISSUE_UPDATE"?(hi?"शिकायत पुश":"Report push"):(hi?"जवाब पुश":"Reply push")}</Text>
                <Switch disabled={prefMutation.isPending} value={pr.push_enabled} onValueChange={v=>prefMutation.mutate({...pr,push_enabled:v})}/>
              </View>
            ))}
            <Text style={styles.sectionTitle}>{hi?"ऐप के अंदर":"In app"}</Text>
            {prefsQuery.data.map((pr) => (
              <View key={pr.category} style={styles.prefRow}>
                <Text style={styles.prefLabel}>{pr.category.replace(/_/g, " ")}</Text>
                <Switch
                  value={pr.in_app_enabled}
                  onValueChange={(val) =>
                    prefMutation.mutate({ ...pr, in_app_enabled: val })
                  }
                  trackColor={{ true: COLORS.emerald }}
                />
              </View>
            ))}
          </View>
        ) : undefined
      }
      ListEmptyComponent={
        notifQuery.isLoading ? (
          <LoadingView label={t.loading} />
        ) : (
          <EmptyView title={lang === "hi" ? "कोई सूचना अलर्ट नहीं है" : "No notifications yet"} />
        )
      }
    />
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: COLORS.bg },
  content: { padding: SPACING.md, paddingBottom: 32 },
  pad: { padding: SPACING.md },
  card: {
    backgroundColor: COLORS.white,
    borderRadius: RADII.lg,
    borderWidth: 1,
    borderColor: COLORS.border,
    padding: SPACING.md,
    gap: 6,
  },
  unread: { borderColor: COLORS.emerald },
  row: { flexDirection: "row", gap: 6 },
  title: { fontSize: 14, fontWeight: "700", color: COLORS.text },
  body: { fontSize: 13, color: COLORS.textMuted },
  date: { fontSize: 11, color: COLORS.textSubtle },
  sectionTitle: { fontSize: 14, fontWeight: "700", color: COLORS.navy },
  prefRow: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    paddingVertical: 4,
  },
  prefLabel: { fontSize: 12, color: COLORS.text, flex: 1 },
});
