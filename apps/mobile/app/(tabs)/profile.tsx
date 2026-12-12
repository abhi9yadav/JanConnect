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
import { useRouter } from "expo-router";
import { useAppContext } from "../../src/context/AppContext";
import { apiDelete, apiPost } from "../../src/lib/api";
import { COLORS, RADII, SPACING } from "../../src/lib/theme";

export default function ProfileTabScreen() {
  const {
    lang,
    setLang,
    t,
    authToken,
    userEmail,
    setAuth,
    logout,
    followedAreas,
    unfollowArea,
    apiBaseUrl,
    setApiBaseUrl,
  } = useAppContext();
  const router = useRouter();

  const [mode, setMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [displayName, setDisplayName] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [serverDraft, setServerDraft] = useState(apiBaseUrl);

  async function submitAuth() {
    if (!email.trim() || !password) return;
    setSubmitting(true);
    try {
      const endpoint = mode === "login" ? "/auth/login" : "/auth/register";
      const payload =
        mode === "login"
          ? { email: email.trim(), password }
          : {
              email: email.trim(),
              password,
              display_name: displayName.trim() || email.split("@")[0],
              preferred_language: lang,
            };
      const res = await apiPost<{ access_token: string; email: string }>(endpoint, payload);
      await setAuth(res.access_token, res.email);
      setPassword("");
    } catch (err) {
      Alert.alert(t.brand, (err as Error).message);
    } finally {
      setSubmitting(false);
    }
  }

  function confirmDeleteAccount() {
    Alert.alert(
      t.deleteAccount,
      lang === "hi"
        ? "क्या आप अपना खाता और व्यक्तिगत पहचान हटाना चाहते हैं?"
        : "Are you sure you want to anonymize and delete your account?",
      [
        { text: t.cancel, style: "cancel" },
        {
          text: t.deleteAccount,
          style: "destructive",
          onPress: async () => {
            try {
              await apiDelete("/auth/me", authToken);
              await logout();
              Alert.alert(t.brand, lang === "hi" ? "खाता हटा दिया गया।" : "Account deleted.");
            } catch (err) {
              Alert.alert("Error", (err as Error).message);
            }
          },
        },
      ]
    );
  }

  return (
    <ScrollView style={styles.container} contentContainerStyle={styles.content}>
      <View style={styles.card}>
        <Text style={styles.cardTitle}>
          {lang === "hi" ? "नागरिक खाता" : "Citizen Account"}
        </Text>

        {authToken ? (
          <View style={styles.authState}>
            <Text style={styles.signedInText}>
              {lang === "hi" ? "साइन इन:" : "Signed in as"} <Text style={styles.bold}>{userEmail}</Text>
            </Text>
            <View style={styles.btnRow}>
              <Pressable onPress={() => logout()} style={styles.secondaryBtn}>
                <Text style={styles.secondaryBtnText}>{t.signOut}</Text>
              </Pressable>
              <Pressable onPress={confirmDeleteAccount} style={styles.dangerBtn}>
                <Text style={styles.dangerBtnText}>{t.deleteAccount}</Text>
              </Pressable>
            </View>
          </View>
        ) : (
          <View style={styles.form}>
            <View style={styles.modeRow}>
              <Pressable
                onPress={() => setMode("login")}
                style={[styles.modeBtn, mode === "login" ? styles.modeBtnActive : undefined]}
              >
                <Text style={[styles.modeText, mode === "login" ? styles.modeTextActive : undefined]}>
                  {t.signIn}
                </Text>
              </Pressable>
              <Pressable
                onPress={() => setMode("register")}
                style={[styles.modeBtn, mode === "register" ? styles.modeBtnActive : undefined]}
              >
                <Text style={[styles.modeText, mode === "register" ? styles.modeTextActive : undefined]}>
                  {t.register}
                </Text>
              </Pressable>
            </View>

            {mode === "register" ? (
              <TextInput
                value={displayName}
                onChangeText={setDisplayName}
                placeholder={lang === "hi" ? "आपका नाम" : "Display Name"}
                placeholderTextColor={COLORS.textSubtle}
                style={styles.input}
              />
            ) : null}

            <TextInput
              value={email}
              onChangeText={setEmail}
              autoCapitalize="none"
              keyboardType="email-address"
              placeholder={lang === "hi" ? "ईमेल" : "Email"}
              placeholderTextColor={COLORS.textSubtle}
              style={styles.input}
            />
            <TextInput
              value={password}
              onChangeText={setPassword}
              secureTextEntry
              placeholder={lang === "hi" ? "पासवर्ड (कम से कम 8 अक्षर)" : "Password (min 8 chars)"}
              placeholderTextColor={COLORS.textSubtle}
              style={styles.input}
            />

            <Pressable
              onPress={submitAuth}
              disabled={submitting}
              style={styles.primaryBtn}
            >
              <Text style={styles.primaryBtnText}>
                {submitting ? t.loading : mode === "login" ? t.signIn : t.register}
              </Text>
            </Pressable>
          </View>
        )}
      </View>

      <View style={styles.card}>
        <Text style={styles.cardTitle}>{t.followedAreas} ({followedAreas.length})</Text>
        {followedAreas.length === 0 ? (
          <Text style={styles.muted}>{t.noFollowedAreas}</Text>
        ) : (
          followedAreas.map((area) => (
            <View key={area.id} style={styles.areaRow}>
              <Pressable onPress={() => router.push(`/area/${area.id}`)} style={{ flex: 1 }}>
                <Text style={styles.areaName}>
                  {lang === "hi" && area.name_hi ? area.name_hi : area.name_en}
                </Text>
                <Text style={styles.areaType}>{area.entity_type}</Text>
              </Pressable>
              <Pressable onPress={() => unfollowArea(area.id)}>
                <Text style={styles.removeText}>{t.unfollow}</Text>
              </Pressable>
            </View>
          ))
        )}
      </View>

      <View style={styles.card}>
        <Pressable onPress={() => router.push("/bookmarks")} style={styles.menuRow}>
          <Ionicons name="bookmark-outline" size={18} color={COLORS.navy} />
          <Text style={styles.menuText}>{t.bookmarks}</Text>
          <Ionicons name="chevron-forward" size={16} color={COLORS.textSubtle} />
        </Pressable>
        <Pressable onPress={() => router.push("/notifications")} style={styles.menuRow}>
          <Ionicons name="notifications-outline" size={18} color={COLORS.navy} />
          <Text style={styles.menuText}>{t.alerts}</Text>
          <Ionicons name="chevron-forward" size={16} color={COLORS.textSubtle} />
        </Pressable>
        <Pressable onPress={() => setLang(lang === "hi" ? "en" : "hi")} style={styles.menuRow}>
          <Ionicons name="language-outline" size={18} color={COLORS.navy} />
          <Text style={styles.menuText}>
            {lang === "hi" ? "भाषा बदलें (English)" : "Switch Language (हिन्दी)"}
          </Text>
          <Ionicons name="chevron-forward" size={16} color={COLORS.textSubtle} />
        </Pressable>
        <Pressable onPress={() => router.push("/about")} style={styles.menuRow}>
          <Ionicons name="information-circle-outline" size={18} color={COLORS.navy} />
          <Text style={styles.menuText}>{t.about}</Text>
          <Ionicons name="chevron-forward" size={16} color={COLORS.textSubtle} />
        </Pressable>
      </View>

      <View style={styles.card}>
        <Text style={styles.cardTitle}>{t.apiServer}</Text>
        <Text style={styles.muted}>
          {lang === "hi"
            ? "फ़ोन पर टेस्ट करने के लिए अपने लैपटॉप का LAN IP दर्ज करें (जैसे http://192.168.1.5:8000/api/v1)"
            : "For physical device testing, set your backend LAN URL (e.g., http://192.168.1.5:8000/api/v1)."}
        </Text>
        <TextInput
          value={serverDraft}
          onChangeText={setServerDraft}
          autoCapitalize="none"
          style={styles.input}
        />
        <Pressable
          onPress={async () => {
            await setApiBaseUrl(serverDraft);
            Alert.alert(t.brand, lang === "hi" ? "API URL अपडेट हो गया।" : "API URL updated.");
          }}
          style={styles.secondaryBtn}
        >
          <Text style={styles.secondaryBtnText}>{t.save}</Text>
        </Pressable>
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
    gap: 10,
  },
  cardTitle: { fontSize: 15, fontWeight: "700", color: COLORS.navy },
  authState: { gap: 10 },
  signedInText: { fontSize: 13, color: COLORS.text },
  bold: { fontWeight: "700" },
  btnRow: { flexDirection: "row", gap: 10 },
  modeRow: { flexDirection: "row", gap: 8 },
  modeBtn: {
    paddingHorizontal: 14,
    paddingVertical: 7,
    borderRadius: RADII.md,
    backgroundColor: "#F1F5F9",
  },
  modeBtnActive: { backgroundColor: COLORS.navy },
  modeText: { fontSize: 12, fontWeight: "700", color: COLORS.textMuted },
  modeTextActive: { color: COLORS.white },
  form: { gap: 10 },
  input: {
    borderWidth: 1,
    borderColor: COLORS.border,
    borderRadius: RADII.md,
    paddingHorizontal: SPACING.md,
    paddingVertical: 9,
    fontSize: 14,
    color: COLORS.text,
    backgroundColor: COLORS.white,
  },
  primaryBtn: {
    backgroundColor: COLORS.emerald,
    borderRadius: RADII.md,
    paddingVertical: 11,
    alignItems: "center",
  },
  primaryBtnText: { color: COLORS.white, fontSize: 14, fontWeight: "700" },
  secondaryBtn: {
    borderWidth: 1,
    borderColor: COLORS.border,
    borderRadius: RADII.md,
    paddingHorizontal: 14,
    paddingVertical: 9,
    alignItems: "center",
  },
  secondaryBtnText: { color: COLORS.navy, fontSize: 13, fontWeight: "600" },
  dangerBtn: {
    backgroundColor: COLORS.red,
    borderRadius: RADII.md,
    paddingHorizontal: 14,
    paddingVertical: 9,
    alignItems: "center",
  },
  dangerBtnText: { color: COLORS.white, fontSize: 13, fontWeight: "600" },
  muted: { fontSize: 12, color: COLORS.textSubtle, lineHeight: 17 },
  areaRow: {
    flexDirection: "row",
    alignItems: "center",
    paddingVertical: 6,
    borderTopWidth: StyleSheet.hairlineWidth,
    borderTopColor: COLORS.border,
  },
  areaName: { fontSize: 14, fontWeight: "600", color: COLORS.text },
  areaType: { fontSize: 11, color: COLORS.textSubtle },
  removeText: { fontSize: 12, color: COLORS.red, fontWeight: "600" },
  menuRow: {
    flexDirection: "row",
    alignItems: "center",
    gap: 10,
    paddingVertical: 8,
    borderBottomWidth: StyleSheet.hairlineWidth,
    borderBottomColor: COLORS.border,
  },
  menuText: { flex: 1, fontSize: 14, color: COLORS.text, fontWeight: "500" },
});
