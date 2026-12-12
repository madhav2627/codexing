package com.codexing.app

import com.codexing.app.data.CodexingRoutes
import com.codexing.app.data.CodexingSession
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class CodexingConfigTest {

    @Test
    fun baseUrlNormalizationAndAllowedHostsWork() {
        assertEquals(CodexingRoutes.PRODUCTION_URL, CodexingRoutes.normalizeBaseUrl(""))
        assertEquals("https://codexing.onrender.com", CodexingRoutes.normalizeBaseUrl("https://codexing.onrender.com/"))
        assertEquals("https://codexing.onrender.com", CodexingRoutes.normalizeBaseUrl("codexing.onrender.com"))

        assertTrue(CodexingRoutes.isAllowedInAppUrl("https://codexing.onrender.com/aptitude", CodexingRoutes.PRODUCTION_URL))
        assertTrue(CodexingRoutes.isAllowedInAppUrl("http://10.0.2.2:5000/login", CodexingRoutes.LOCAL_EMULATOR_URL))
        assertFalse(CodexingRoutes.isAllowedInAppUrl("https://github.com/madhav2627/codexing", CodexingRoutes.PRODUCTION_URL))
    }

    @Test
    fun authScreensAndBottomTabsMatchRoutes() {
        assertTrue(CodexingRoutes.isAuthScreenPath("/login"))
        assertTrue(CodexingRoutes.isAuthScreenPath("/reset-password?token=abc"))
        assertFalse(CodexingRoutes.isAuthScreenPath("/dashboard"))
        assertFalse(CodexingRoutes.isAuthScreenPath("/admin/aptitude/ai-settings"))

        assertEquals(0, CodexingRoutes.activeBottomTabIndex("/dashboard"))
        assertEquals(1, CodexingRoutes.activeBottomTabIndex("/learn/python"))
        assertEquals(2, CodexingRoutes.activeBottomTabIndex("/problems/two-sum"))
        assertEquals(3, CodexingRoutes.activeBottomTabIndex("/aptitude/topic/percentages"))
        assertEquals(4, CodexingRoutes.activeBottomTabIndex("/admin/aptitude/ai-settings"))
    }

    @Test
    fun adminRoleSyncEnablesAdminShortcutsSafely() {
        val student = CodexingSession(authenticated = true, role = "STUDENT")
        val admin = CodexingSession(authenticated = true, role = "ADMIN")
        val host = CodexingSession(authenticated = true, role = "HOST")

        assertFalse(student.isAdminOrHost)
        assertTrue(admin.isAdminOrHost)
        assertTrue(host.isAdminOrHost)
    }
}
