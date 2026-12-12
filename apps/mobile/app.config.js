module.exports = ({config}) => {
  const projectId = process.env.EXPO_PUBLIC_EAS_PROJECT_ID;
  if (projectId) config.extra = {...config.extra, eas: {...config.extra?.eas, projectId}};
  if (process.env.GOOGLE_SERVICES_JSON) config.android.googleServicesFile = process.env.GOOGLE_SERVICES_JSON;
  try { require.resolve("expo-notifications"); } catch { return config; }
  return {...config, plugins: [...config.plugins, "expo-notifications"]};
};
