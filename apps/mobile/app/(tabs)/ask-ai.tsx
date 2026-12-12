import React, { useState } from "react";
import {
  ActivityIndicator,
  KeyboardAvoidingView,
  Linking,
  Platform,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  View,
} from "react-native";
import { Ionicons } from "@expo/vector-icons";
import { useRouter } from "expo-router";
import { Badge, DisclaimerBanner } from "../../src/components/CivicBadges";
import { useAppContext } from "../../src/context/AppContext";
import { apiPost } from "../../src/lib/api";
import { COLORS, RADII, SPACING } from "../../src/lib/theme";
import { AskAIResponse, AskCitation } from "../../src/lib/types";

const SAMPLE_QUESTIONS_HI = [
  "मेरे क्षेत्र में जलापूर्ति या सड़क से संबंधित कौन से कार्य दर्ज हैं?",
  "मुझे किसी स्थानीय समस्या की शिकायत कहाँ करनी चाहिए?",
  "शिक्षा या स्वास्थ्य से संबंधित कौन सी निविदाएँ प्रकाशित हैं?",
];

const SAMPLE_QUESTIONS_EN = [
  "Which water supply or road projects are officially recorded?",
  "Where should I file an official local civic grievance?",
  "What education or healthcare tenders are currently published?",
];

export default function AskAITabScreen() {
  const { lang, followedAreas } = useAppContext();
  const router = useRouter();
  const [question, setQuestion] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [response, setResponse] = useState<AskAIResponse | null>(null);

  const samples = lang === "hi" ? SAMPLE_QUESTIONS_HI : SAMPLE_QUESTIONS_EN;

  async function askQuestion(qText: string) {
    const trimmed = qText.trim();
    if (!trimmed) return;
    setLoading(true);
    setError("");
    try {
      const data = await apiPost<AskAIResponse>("/ai/ask", {
        question: trimmed,
        language: lang,
        area_id: followedAreas[0]?.id || null,
      });
      setResponse(data);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setLoading(false);
    }
  }

  function openCitation(c: AskCitation) {
    if (c.record_type === "PROJECT") {
      router.push(`/projects/${c.id}`);
    } else if (c.record_type === "SCHEME") {
      router.push(`/schemes/${c.id}`);
    } else if (c.record_type === "NOTICE") {
      router.push("/notices");
    } else if (c.record_type === "TENDER") {
      router.push("/tenders");
    } else if (c.source_url) {
      Linking.openURL(c.source_url);
    }
  }

  return (
    <KeyboardAvoidingView
      style={styles.flex}
      behavior={Platform.OS === "ios" ? "padding" : undefined}
    >
      <ScrollView style={styles.flex} contentContainerStyle={styles.content}>
        <DisclaimerBanner
          text={
            lang === "hi"
              ? "AI जन सहायक केवल प्रकाशित सरकारी अभिलेखों से उत्तर देता है। प्रत्येक उत्तर के साथ स्रोत लिंक और तिथि दी जाती है।"
              : "AI Jan Sahayak answers strictly from published official records with source links, dates, and uncertainty disclosures."
          }
        />

        <Text style={styles.sampleHeading}>
          {lang === "hi" ? "उदाहरण प्रश्न" : "Sample Questions"}
        </Text>
        <View style={styles.samples}>
          {samples.map((sq) => (
            <Pressable
              key={sq}
              onPress={() => {
                setQuestion(sq);
                askQuestion(sq);
              }}
              style={styles.samplePill}
            >
              <Text style={styles.sampleText}>{sq}</Text>
            </Pressable>
          ))}
        </View>

        <View style={styles.inputRow}>
          <TextInput
            value={question}
            onChangeText={setQuestion}
            placeholder={
              lang === "hi"
                ? "अपना प्रश्न हिंदी या अंग्रेजी में लिखें..."
                : "Ask about projects, notices, tenders, or grievances..."
            }
            placeholderTextColor={COLORS.textSubtle}
            multiline
            style={styles.input}
          />
          <Pressable
            onPress={() => askQuestion(question)}
            disabled={loading || !question.trim()}
            style={[
              styles.askBtn,
              loading || !question.trim() ? styles.askBtnDisabled : undefined,
            ]}
          >
            {loading ? (
              <ActivityIndicator size="small" color={COLORS.white} />
            ) : (
              <Ionicons name="send" size={18} color={COLORS.white} />
            )}
          </Pressable>
        </View>

        {error ? (
          <View style={styles.errorBox}>
            <Text style={styles.errorText}>{error}</Text>
          </View>
        ) : null}

        {response ? (
          <View style={styles.answerCard}>
            <View style={styles.answerBadges}>
              <Badge
                label={response.grounded ? (lang === "hi" ? "स्रोत-आधारित" : "Source-Grounded") : "Fallback"}
                tone="emerald"
              />
              <Badge label={response.ai_mode} tone="slate" />
            </View>
            <Text style={styles.answerText}>{response.answer}</Text>

            {response.uncertainty_note ? (
              <View style={styles.uncertaintyBox}>
                <Text style={styles.uncertaintyText}>{response.uncertainty_note}</Text>
              </View>
            ) : null}

            {response.citations.length > 0 ? (
              <View style={styles.citationsSection}>
                <Text style={styles.citationsTitle}>
                  {lang === "hi" ? "संदर्भित अभिलेख" : "Cited Official Records"}
                </Text>
                {response.citations.map((c) => (
                  <Pressable
                    key={`${c.record_type}-${c.id}`}
                    onPress={() => openCitation(c)}
                    style={styles.citationCard}
                  >
                    <View style={styles.citationRow}>
                      <Badge label={c.record_type} tone="navy" />
                      <Badge label={c.status} tone="slate" />
                    </View>
                    <Text style={styles.citationTitle}>{c.title}</Text>
                    <Text style={styles.citationMeta}>
                      {c.geographic_scope}
                      {c.document_date ? ` • ${c.document_date}` : ""}
                    </Text>
                    {c.source_url ? (
                      <Pressable
                        onPress={() => Linking.openURL(c.source_url!)}
                        style={styles.sourceLink}
                      >
                        <Text style={styles.sourceLinkText}>{c.source_url}</Text>
                      </Pressable>
                    ) : null}
                  </Pressable>
                ))}
              </View>
            ) : null}
          </View>
        ) : null}
      </ScrollView>
    </KeyboardAvoidingView>
  );
}

const styles = StyleSheet.create({
  flex: { flex: 1, backgroundColor: COLORS.bg },
  content: { padding: SPACING.md, gap: SPACING.md, paddingBottom: 32 },
  sampleHeading: { fontSize: 12, fontWeight: "700", color: COLORS.navy },
  samples: { gap: 8 },
  samplePill: {
    backgroundColor: COLORS.white,
    borderWidth: 1,
    borderColor: COLORS.border,
    borderRadius: RADII.md,
    paddingHorizontal: SPACING.md,
    paddingVertical: 9,
  },
  sampleText: { fontSize: 13, color: COLORS.navy },
  inputRow: { flexDirection: "row", gap: 8, alignItems: "flex-end" },
  input: {
    flex: 1,
    minHeight: 48,
    maxHeight: 110,
    backgroundColor: COLORS.white,
    borderWidth: 1,
    borderColor: COLORS.border,
    borderRadius: RADII.md,
    paddingHorizontal: SPACING.md,
    paddingVertical: 10,
    fontSize: 14,
    color: COLORS.text,
  },
  askBtn: {
    width: 48,
    height: 48,
    borderRadius: RADII.md,
    backgroundColor: COLORS.emerald,
    alignItems: "center",
    justifyContent: "center",
  },
  askBtnDisabled: { opacity: 0.5 },
  errorBox: {
    backgroundColor: COLORS.redSoft,
    borderRadius: RADII.md,
    padding: SPACING.md,
  },
  errorText: { fontSize: 13, color: COLORS.red },
  answerCard: {
    backgroundColor: COLORS.white,
    borderRadius: RADII.lg,
    borderWidth: 1,
    borderColor: COLORS.border,
    padding: SPACING.md,
    gap: 12,
  },
  answerBadges: { flexDirection: "row", gap: 6 },
  answerText: { fontSize: 14, lineHeight: 22, color: COLORS.text },
  uncertaintyBox: {
    backgroundColor: COLORS.amberSoft,
    borderColor: COLORS.amberBorder,
    borderWidth: 1,
    borderRadius: RADII.md,
    padding: SPACING.sm,
  },
  uncertaintyText: { fontSize: 12, color: "#78350F", lineHeight: 17 },
  citationsSection: { gap: 8, paddingTop: 4 },
  citationsTitle: { fontSize: 13, fontWeight: "700", color: COLORS.navy },
  citationCard: {
    backgroundColor: COLORS.bg,
    borderRadius: RADII.md,
    borderWidth: 1,
    borderColor: COLORS.border,
    padding: SPACING.sm,
    gap: 4,
  },
  citationRow: { flexDirection: "row", gap: 6 },
  citationTitle: { fontSize: 13, fontWeight: "600", color: COLORS.text },
  citationMeta: { fontSize: 11, color: COLORS.textSubtle },
  sourceLink: { marginTop: 2 },
  sourceLinkText: { fontSize: 11, color: COLORS.emerald, textDecorationLine: "underline" },
});
