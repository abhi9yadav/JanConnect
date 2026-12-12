import React from "react";
import { Pressable, Text } from "react-native";
import { Tabs, useRouter } from "expo-router";
import { Ionicons } from "@expo/vector-icons";
import { useAppContext } from "../../src/context/AppContext";
import { COLORS } from "../../src/lib/theme";

export default function TabsLayout() {
  const { lang, setLang, t } = useAppContext();
  const router = useRouter();

  const headerRight = () => (
    <Pressable
      onPress={() => setLang(lang === "hi" ? "en" : "hi")}
      style={{
        marginRight: 14,
        backgroundColor: COLORS.navyLight,
        paddingHorizontal: 10,
        paddingVertical: 5,
        borderRadius: 999,
      }}
    >
      <Text style={{ color: COLORS.white, fontSize: 12, fontWeight: "700" }}>
        {t.langSwitch}
      </Text>
    </Pressable>
  );

  const headerSearch = () => (
    <Pressable
      onPress={() => router.push("/search")}
      style={{ marginRight: 10, padding: 4 }}
      accessibilityLabel={t.search}
    >
      <Ionicons name="search" size={20} color={COLORS.white} />
    </Pressable>
  );

  return (
    <Tabs
      screenOptions={{
        headerStyle: { backgroundColor: COLORS.navy },
        headerTintColor: COLORS.white,
        headerTitleStyle: { fontWeight: "700" },
        tabBarActiveTintColor: COLORS.emerald,
        tabBarInactiveTintColor: COLORS.textSubtle,
        tabBarStyle: {
          borderTopColor: COLORS.border,
          backgroundColor: COLORS.white,
        },
        headerRight,
      }}
    >
      <Tabs.Screen
        name="index"
        options={{
          title: t.tabFeed,
          headerTitle: t.brand,
          headerLeft: headerSearch,
          tabBarIcon: ({ color, size }) => (
            <Ionicons name="newspaper-outline" size={size} color={color as string} />
          ),
        }}
      />
      <Tabs.Screen
        name="explore"
        options={{
          title: t.tabExplore,
          tabBarIcon: ({ color, size }) => (
            <Ionicons name="map-outline" size={size} color={color as string} />
          ),
        }}
      />
      <Tabs.Screen
        name="chaupal"
        options={{
          title: t.tabChaupal,
          tabBarIcon: ({ color, size }) => (
            <Ionicons name="people-outline" size={size} color={color as string} />
          ),
        }}
      />
      <Tabs.Screen
        name="ask-ai"
        options={{
          title: t.tabAskAI,
          tabBarIcon: ({ color, size }) => (
            <Ionicons name="sparkles-outline" size={size} color={color as string} />
          ),
        }}
      />
      <Tabs.Screen
        name="profile"
        options={{
          title: t.tabProfile,
          tabBarIcon: ({ color, size }) => (
            <Ionicons name="person-circle-outline" size={size} color={color as string} />
          ),
        }}
      />
    </Tabs>
  );
}
