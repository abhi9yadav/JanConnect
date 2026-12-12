import React from "react";
import { Stack } from "expo-router";
import { StatusBar } from "expo-status-bar";
import { SafeAreaProvider } from "react-native-safe-area-context";
import { AppProviders, useAppContext } from "../src/context/AppContext";
import { COLORS } from "../src/lib/theme";

function RootNavigator() {
  const { t } = useAppContext();

  return (
    <>
      <StatusBar style="light" />
      <Stack
        screenOptions={{
          headerStyle: { backgroundColor: COLORS.navy },
          headerTintColor: COLORS.white,
          headerTitleStyle: { fontWeight: "700", fontSize: 17 },
          contentStyle: { backgroundColor: COLORS.bg },
        }}
      >
        <Stack.Screen name="(tabs)" options={{ headerShown: false }} />
        <Stack.Screen name="projects/index" options={{ title: t.projects }} />
        <Stack.Screen name="projects/[projectId]" options={{ title: t.projects }} />
        <Stack.Screen name="notices/index" options={{ title: t.notices }} />
        <Stack.Screen name="tenders/index" options={{ title: t.tenders }} />
        <Stack.Screen name="schemes/index" options={{ title: t.schemes }} />
        <Stack.Screen name="schemes/[schemeId]" options={{ title: t.schemes }} />
        <Stack.Screen name="area/[areaId]" options={{ title: t.tabExplore }} />
        <Stack.Screen name="community/[communityId]" options={{ title: t.tabChaupal }} />
        <Stack.Screen name="community/post/[postId]" options={{ title: t.tabChaupal }} />
        <Stack.Screen name="demands/index" options={{ title: t.demands }} />
        <Stack.Screen name="report/index" options={{ title: t.reportIssue }} />
        <Stack.Screen name="notifications/index" options={{ title: t.alerts }} />
        <Stack.Screen name="bookmarks/index" options={{ title: t.bookmarks }} />
        <Stack.Screen name="search/index" options={{ title: t.search }} />
        <Stack.Screen name="about" options={{ title: t.about }} />
      </Stack>
    </>
  );
}

export default function RootLayout() {
  return (
    <SafeAreaProvider>
      <AppProviders>
        <RootNavigator />
      </AppProviders>
    </SafeAreaProvider>
  );
}
