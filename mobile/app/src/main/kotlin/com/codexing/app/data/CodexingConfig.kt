package com.codexing.app.data

import android.content.Context
import android.webkit.CookieManager
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URI
import java.net.URL

data class NavShortcut(
    val label: String,
    val path: String,
    val subtitle: String = "",
)

data class CodexingSession(
    val authenticated: Boolean = false,
    val fullName: String = "",
    val firstName: String = "",
    val initials: String = "CC",
    val email: String = "",
    val role: String = "STUDENT",
    val totalXp: Int = 0,
    val currentStreak: Int = 0,
    val unreadNotifications: Int = 0,
) {
    val isAdminOrHost: Boolean
        get() = authenticated && (role.equals("HOST", ignoreCase = true) || role.equals("ADMIN", ignoreCase = true))
}

object CodexingRoutes {
    const val PRODUCTION_URL = "https://codexing.onrender.com"
    const val LOCAL_EMULATOR_URL = "http://10.0.2.2:5000"

    val bottomTabs = listOf(
        NavShortcut("Home", "/dashboard"),
        NavShortcut("Learn", "/learn"),
        NavShortcut("Problems", "/problems"),
        NavShortcut("Aptitude", "/aptitude"),
    )

    val workspaceShortcuts = listOf(
        NavShortcut("Dashboard", "/dashboard", "Progress, XP & daily goals"),
        NavShortcut("Learn", "/learn", "Python & Java modules"),
        NavShortcut("Problems", "/problems", "DSA & coding practice"),
        NavShortcut("Aptitude Arena", "/aptitude", "Quant, Logical & Verbal prep"),
        NavShortcut("Practice IDE", "/ide", "Multi-language code sandbox"),
        NavShortcut("Contests", "/contests", "Timed coding rounds"),
        NavShortcut("Daily Challenge", "/daily-challenge", "Streak bonus problem"),
        NavShortcut("Leaderboard", "/leaderboard", "Peer rankings"),
        NavShortcut("Community", "/community", "Discussions & announcements"),
        NavShortcut("My Profile", "/profile", "Badges, stats & history"),
        NavShortcut("Settings", "/settings", "Theme & account settings"),
    )

    val adminShortcuts = listOf(
        NavShortcut("Admin Dashboard", "/admin", "Platform overview"),
        NavShortcut("Aptitude Overview", "/admin/aptitude", "Categories, topics & attempts"),
        NavShortcut("AI Settings", "/admin/aptitude/ai-settings", "Gemini & OpenRouter keys"),
        NavShortcut("Question Bank", "/admin/aptitude/questions", "Manage & preview MCQs"),
        NavShortcut("Bulk / PDF Import", "/admin/aptitude/import", "CSV, JSON, XLSX & PDF OCR"),
        NavShortcut("Mock Test Manager", "/admin/aptitude/mocks", "Sectional & placement mocks"),
        NavShortcut("Daily Challenges", "/admin/aptitude/daily", "Schedule aptitude sprints"),
        NavShortcut("Syllabus Manager", "/admin/aptitude/syllabus", "Modules, topics & notes"),
        NavShortcut("Aptitude Analytics", "/admin/aptitude/analytics", "Accuracy & item stats"),
        NavShortcut("Problem Manager", "/admin/problems", "Create & edit challenges"),
        NavShortcut("Learning Content", "/admin/learn", "Manage lessons & courses"),
        NavShortcut("Student Manager", "/admin/students", "Invites, roles & reset links"),
        NavShortcut("Platform Settings", "/admin/settings", "Registration & compiler"),
    )

    private val authPaths = setOf(
        "/login",
        "/register",
        "/forgot-password",
        "/reset-password",
        "/verify-email-pending",
        "/pending-approval",
        "/onboarding",
    )

    fun normalizeBaseUrl(raw: String): String {
        val cleaned = raw.trim().trimEnd('/')
        if (cleaned.isEmpty()) return PRODUCTION_URL
        return if (cleaned.startsWith("http://") || cleaned.startsWith("https://")) {
            cleaned
        } else {
            "https://$cleaned"
        }
    }

    fun isAuthScreenPath(path: String?): Boolean {
        val clean = (path ?: "/").substringBefore('?').trimEnd('/').ifEmpty { "/" }
        return authPaths.any { clean == it || clean.startsWith("$it/") }
    }

    fun isAllowedInAppUrl(url: String, configuredBaseUrl: String): Boolean {
        return try {
            val targetHost = URI(url).host?.lowercase() ?: return false
            val baseHost = URI(configuredBaseUrl).host?.lowercase() ?: "codexing.onrender.com"
            targetHost == baseHost ||
                targetHost == "codexing.onrender.com" ||
                targetHost == "10.0.2.2" ||
                targetHost == "127.0.0.1" ||
                targetHost == "localhost"
        } catch (_: Exception) {
            false
        }
    }

    fun activeBottomTabIndex(currentPath: String?): Int {
        val p = (currentPath ?: "").lowercase()
        return when {
            p == "/" || p.startsWith("/dashboard") -> 0
            p.startsWith("/learn") -> 1
            p.startsWith("/problems") -> 2
            p.startsWith("/aptitude") && !p.startsWith("/admin/aptitude") -> 3
            else -> 4
        }
    }
}

class CodexingServerPrefs(context: Context) {
    private val prefs = context.getSharedPreferences("codexing_mobile_prefs", Context.MODE_PRIVATE)

    fun getBaseUrl(): String {
        val saved = prefs.getString("base_url", CodexingRoutes.PRODUCTION_URL) ?: CodexingRoutes.PRODUCTION_URL
        return CodexingRoutes.normalizeBaseUrl(saved)
    }

    fun setBaseUrl(url: String): String {
        val normalized = CodexingRoutes.normalizeBaseUrl(url)
        prefs.edit().putString("base_url", normalized).apply()
        return normalized
    }
}

object CodexingApiSync {
    suspend fun fetchSessionState(baseUrl: String): CodexingSession = withContext(Dispatchers.IO) {
        val normalized = CodexingRoutes.normalizeBaseUrl(baseUrl)
        val cookieHeader = try {
            CookieManager.getInstance().getCookie(normalized).orEmpty()
        } catch (_: Exception) {
            ""
        }
        if (cookieHeader.isBlank()) {
            return@withContext CodexingSession(authenticated = false)
        }

        var conn: HttpURLConnection? = null
        try {
            conn = (URL("$normalized/api/auth/me").openConnection() as HttpURLConnection).apply {
                requestMethod = "GET"
                connectTimeout = 8_000
                readTimeout = 8_000
                setRequestProperty("Accept", "application/json")
                setRequestProperty("Cookie", cookieHeader)
                setRequestProperty("User-Agent", "CodexingAndroid/1.0")
            }
            if (conn.responseCode !in 200..299) {
                return@withContext CodexingSession(authenticated = false)
            }
            val body = conn.inputStream.bufferedReader().use { it.readText() }
            val json = JSONObject(body)
            val authed = json.optBoolean("authenticated", false)
            if (!authed) return@withContext CodexingSession(authenticated = false)
            val userObj = json.optJSONObject("user") ?: return@withContext CodexingSession(authenticated = false)
            CodexingSession(
                authenticated = true,
                fullName = userObj.optString("full_name", "Codexing User"),
                firstName = userObj.optString("first_name", "Coder"),
                initials = userObj.optString("initials", "CC"),
                email = userObj.optString("email", ""),
                role = userObj.optString("role", "STUDENT"),
                totalXp = userObj.optInt("total_xp", 0),
                currentStreak = userObj.optInt("current_streak", 0),
                unreadNotifications = json.optInt("unread_notifications", 0),
            )
        } catch (_: Exception) {
            CodexingSession(authenticated = false)
        } finally {
            conn?.disconnect()
        }
    }
}
