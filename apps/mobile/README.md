# JanConnect Mobile App (`apps/mobile`)

React Native + Expo (SDK 58) + Expo Router mobile application for **JanConnect** (Android & iOS).

## Features

- **Hindi-first (`hi`) & English (`en`)** bilingual UI with persisted preference
- **Local Civic Feed**: Published Projects, Notices, Tenders, and Schemes filtered by followed areas
- **Area Explorer & Dashboards**: Search Districts, Tehsils, Blocks, Villages, and Constituencies (never hardcoded), follow/unfollow areas, view non-hierarchical relationships & area counts
- **Public Development Ledger**: Project financials (`Information not available` when `NULL`), timeline events, original government source links, citizen observations, bookmarks, and native sharing
- **Digital Chaupal**: Join local communities, read & publish discussions, vote in polls, react, reply, and report abuse
- **Public Demands & Field Observations**: Submit citizen observations with optional photo (`expo-image-picker`) & GPS (`expo-location`), plus support/raise public demands with official grievance portal disclosure
- **AI Jan Sahayak**: Source-grounded Q&A with clickable citations and dates
- **Citizen Account & Settings**: Sign in, register, delete/anonymize account, notification preferences, and configurable API Server URL for physical device testing

## Running Locally

1. Start the FastAPI backend from the repo root:
   ```bash
   uvicorn backend.app.main:app --host 0.0.0.0 --port 8000 --reload
   ```
2. Start Expo from `apps/mobile`:
   ```bash
   cd apps/mobile
   npm install
   npx expo start
   ```
3. Scan the QR code with **Expo Go** on Android/iOS, or press `a` for Android emulator (`http://10.0.2.2:8000/api/v1` is used automatically on Android).
   - On a physical phone over Wi-Fi, open the **Profile** tab in the app and set **API Server URL** to `http://<YOUR_PC_LAN_IP>:8000/api/v1` (or set `EXPO_PUBLIC_API_URL`).
