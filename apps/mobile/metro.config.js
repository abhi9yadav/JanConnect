const { getDefaultConfig } = require("expo/metro-config");
const config = getDefaultConfig(__dirname);
// The Expo Go preview also works before installing the optional native push module.
let installed = false;
try { require.resolve("expo-notifications"); installed = true; } catch {}
if (!installed) {
  config.resolver.resolveRequest = (context, name, platform) =>
    name === "expo-notifications" ? {type: "empty"} : context.resolveRequest(context, name, platform);
}
module.exports = config;
