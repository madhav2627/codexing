# Codexing Android App (`com.codexing.app`)

Native Kotlin + Jetpack Compose hybrid Android client synced live with **[https://codexing.onrender.com](https://codexing.onrender.com)**.

## Features
- **Live Content Sync (Zero Drift):** Connects directly to `https://codexing.onrender.com`, automatically reflecting every course, coding problem, aptitude module/topic/question, mock test, daily challenge, and admin update made on the website.
- **Role-Synced Navigation & Admin Management:** Checks `/api/auth/me` using active session cookies; shows Student Workspace shortcuts (`Home`, `Learn`, `Problems`, `Aptitude`, `Practice IDE`, `Contests`, `Leaderboard`, `Community`, `Profile`) to all users and unlocks the **Admin Panel & Aptitude Management** grid (`AI Settings`, `Question Bank`, `Bulk / PDF Import`, `Mock Test Manager`, `Daily Challenges`, `Student Manager`) automatically when signed in as `HOST` or `ADMIN`.
- **Native Android Capabilities:**
  - Dark-themed Jetpack Compose navigation bar, top bar with XP badge, notifications bell, and splash screen
  - `SwipeRefreshLayout` pull-to-refresh (only when scrolled to top so editors & tables scroll cleanly)
  - Multi-file upload picker (`onShowFileChooser`) supporting `.pdf`, `.csv`, `.xlsx`, `.json`, and images
  - Native download manager + `blob:` download bridge saving CSV/XLSX/JSON exports to `Downloads`
  - System back-button history navigation, deep links (`https://codexing.onrender.com`), offline retry overlay, and optional server endpoint switcher (Production vs `http://10.0.2.2:5000`)

## Build & Install APK
```powershell
cd mobile
.\gradlew.bat testDebugUnitTest assembleDebug
```
Output APK: `mobile/app/build/outputs/apk/debug/app-debug.apk`
