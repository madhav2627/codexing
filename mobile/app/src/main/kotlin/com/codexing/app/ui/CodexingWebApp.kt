package com.codexing.app.ui

import android.annotation.SuppressLint
import android.app.Activity
import android.app.DownloadManager
import android.content.ContentValues
import android.content.Context
import android.content.Intent
import android.graphics.Bitmap
import android.graphics.Matrix
import android.graphics.SurfaceTexture
import android.media.MediaPlayer
import android.net.Uri
import android.os.Build
import android.os.Environment
import android.provider.MediaStore
import android.util.Base64
import android.view.Surface
import android.view.TextureView
import android.view.ViewGroup
import android.webkit.CookieManager
import android.webkit.DownloadListener
import android.webkit.JavascriptInterface
import android.webkit.URLUtil
import android.webkit.ValueCallback
import android.webkit.WebChromeClient
import android.webkit.WebResourceError
import android.webkit.WebResourceRequest
import android.webkit.WebSettings
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.Toast
import androidx.activity.compose.BackHandler
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.core.tween
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.grid.GridCells
import androidx.compose.foundation.lazy.grid.LazyVerticalGrid
import androidx.compose.foundation.lazy.grid.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Badge
import androidx.compose.material3.BadgedBox
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.NavigationBarItemDefaults
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TopAppBar
import androidx.compose.material3.TopAppBarDefaults
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.viewinterop.AndroidView
import androidx.swiperefreshlayout.widget.SwipeRefreshLayout
import com.codexing.app.R
import com.codexing.app.data.CodexingApiSync
import com.codexing.app.data.CodexingRoutes
import com.codexing.app.data.CodexingServerPrefs
import com.codexing.app.data.CodexingSession
import com.codexing.app.data.NavShortcut
import com.codexing.app.ui.theme.AccentBlue
import com.codexing.app.ui.theme.AccentBlueSubtle
import com.codexing.app.ui.theme.BorderLine
import com.codexing.app.ui.theme.CanvasDark
import com.codexing.app.ui.theme.DangerRed
import com.codexing.app.ui.theme.ElevatedDark
import com.codexing.app.ui.theme.InkFaint
import com.codexing.app.ui.theme.InkMuted
import com.codexing.app.ui.theme.InkPrimary
import com.codexing.app.ui.theme.SubtleDark
import com.codexing.app.ui.theme.SuccessGreen
import com.codexing.app.ui.theme.SurfaceDark
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import java.io.File
import java.io.FileOutputStream
import java.net.URI

private class BlobDownloadBridge(private val context: Context) {
    @JavascriptInterface
    fun saveBase64File(base64Payload: String, rawFilename: String, mimeType: String) {
        try {
            val cleanBase64 = base64Payload.substringAfter(",", base64Payload)
            val bytes = Base64.decode(cleanBase64, Base64.DEFAULT)
            val safeName = rawFilename.replace(Regex("[^A-Za-z0-9._-]"), "_").ifBlank { "codexing_export.dat" }
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
                val values = ContentValues().apply {
                    put(MediaStore.Downloads.DISPLAY_NAME, safeName)
                    put(MediaStore.Downloads.MIME_TYPE, mimeType.ifBlank { "application/octet-stream" })
                    put(MediaStore.Downloads.RELATIVE_PATH, Environment.DIRECTORY_DOWNLOADS)
                }
                val resolver = context.contentResolver
                val uri = resolver.insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, values)
                if (uri != null) {
                    resolver.openOutputStream(uri)?.use { it.write(bytes) }
                }
            } else {
                @Suppress("DEPRECATION")
                val dir = Environment.getExternalStoragePublicDirectory(Environment.DIRECTORY_DOWNLOADS)
                dir.mkdirs()
                FileOutputStream(File(dir, safeName)).use { it.write(bytes) }
            }
            (context as? Activity)?.runOnUiThread {
                Toast.makeText(context, "Saved to Downloads: $safeName", Toast.LENGTH_SHORT).show()
            }
        } catch (_: Exception) {
            (context as? Activity)?.runOnUiThread {
                Toast.makeText(context, "Could not save exported file.", Toast.LENGTH_SHORT).show()
            }
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun CodexingWebApp(initialDeepLink: String? = null) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    val serverPrefs = remember { CodexingServerPrefs(context) }

    var baseUrl by remember { mutableStateOf(serverPrefs.getBaseUrl()) }
    var webViewRef by remember { mutableStateOf<WebView?>(null) }
    var swipeRefreshRef by remember { mutableStateOf<SwipeRefreshLayout?>(null) }

    var currentUrl by remember { mutableStateOf(initialDeepLink ?: baseUrl) }
    var currentPath by remember { mutableStateOf("/") }
    var pageTitle by remember { mutableStateOf("Codexing") }
    var loadProgress by remember { mutableIntStateOf(0) }
    var isRefreshing by remember { mutableStateOf(false) }
    var showSplash by remember { mutableStateOf(true) }
    var splashMinElapsed by remember { mutableStateOf(false) }
    var splashWebReady by remember { mutableStateOf(false) }
    var splashCanSkip by remember { mutableStateOf(false) }
    var splashSlowWait by remember { mutableStateOf(false) }
    var errorMessage by remember { mutableStateOf<String?>(null) }
    var canGoBack by remember { mutableStateOf(false) }

    var session by remember { mutableStateOf(CodexingSession()) }
    var showMoreSheet by remember { mutableStateOf(false) }
    var showServerDialog by remember { mutableStateOf(false) }

    var pendingFileCallback by remember { mutableStateOf<ValueCallback<Array<Uri>>?>(null) }

    val fileChooserLauncher = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.StartActivityForResult(),
    ) { result ->
        val callback = pendingFileCallback
        pendingFileCallback = null
        if (callback == null) return@rememberLauncherForActivityResult

        if (result.resultCode != Activity.RESULT_OK || result.data == null) {
            callback.onReceiveValue(null)
            return@rememberLauncherForActivityResult
        }

        val data = result.data
        val uris = mutableListOf<Uri>()
        data?.clipData?.let { clip ->
            for (i in 0 until clip.itemCount) {
                clip.getItemAt(i).uri?.let { uris.add(it) }
            }
        }
        data?.data?.let { single ->
            if (uris.isEmpty()) uris.add(single)
        }
        callback.onReceiveValue(if (uris.isEmpty()) null else uris.toTypedArray())
    }

    fun navigateToPath(path: String) {
        val cleanPath = if (path.startsWith("/")) path else "/$path"
        errorMessage = null
        webViewRef?.loadUrl("$baseUrl$cleanPath")
    }

    fun syncSessionNow() {
        scope.launch {
            session = CodexingApiSync.fetchSessionState(baseUrl)
        }
    }

    LaunchedEffect(baseUrl) {
        syncSessionNow()
    }

    LaunchedEffect(showSplash) {
        if (showSplash) {
            splashMinElapsed = false
            splashCanSkip = false
            splashSlowWait = false
            delay(1400L)
            splashCanSkip = true
            delay(2800L)
            splashMinElapsed = true
            if (!splashWebReady && errorMessage == null) {
                splashSlowWait = true
                delay(8000L)
                if (showSplash && !splashWebReady) {
                    showSplash = false
                }
            }
        }
    }

    LaunchedEffect(splashMinElapsed, splashWebReady, errorMessage) {
        if (showSplash && (errorMessage != null || (splashMinElapsed && splashWebReady))) {
            showSplash = false
        }
    }

    LaunchedEffect(initialDeepLink) {
        if (!initialDeepLink.isNullOrBlank()) {
            webViewRef?.loadUrl(initialDeepLink)
        }
    }

    BackHandler(enabled = showMoreSheet || canGoBack) {
        when {
            showMoreSheet -> showMoreSheet = false
            webViewRef?.canGoBack() == true -> webViewRef?.goBack()
        }
    }

    val isAuthScreen = CodexingRoutes.isAuthScreenPath(currentPath)
    val activeTabIdx = CodexingRoutes.activeBottomTabIndex(currentPath)

    Box(modifier = Modifier.fillMaxSize()) {
        Scaffold(
        modifier = Modifier
            .fillMaxSize()
            .background(CanvasDark),
        containerColor = CanvasDark,
        topBar = {
            Column(
                modifier = Modifier
                    .fillMaxWidth()
                    .background(SurfaceDark)
                    .statusBarsPadding(),
            ) {
                TopAppBar(
                    colors = TopAppBarDefaults.topAppBarColors(
                        containerColor = SurfaceDark,
                        titleContentColor = InkPrimary,
                    ),
                    title = {
                        Row(
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.spacedBy(10.dp),
                        ) {
                            Image(
                                painter = painterResource(R.drawable.codexing_logo),
                                contentDescription = "Codexing Logo",
                                contentScale = ContentScale.Crop,
                                modifier = Modifier
                                    .size(30.dp)
                                    .clip(RoundedCornerShape(8.dp)),
                            )
                            Column(modifier = Modifier.weight(1f, fill = false)) {
                                Text(
                                    text = pageTitle.removeSuffix(" — Codexing").ifBlank { "Codexing" },
                                    fontSize = 15.sp,
                                    fontWeight = FontWeight.SemiBold,
                                    color = InkPrimary,
                                    maxLines = 1,
                                    overflow = TextOverflow.Ellipsis,
                                )
                                if (session.authenticated) {
                                    Text(
                                        text = if (session.isAdminOrHost) {
                                            "${session.role} · ${session.totalXp} XP"
                                        } else {
                                            "${session.firstName} · ${session.totalXp} XP"
                                        },
                                        fontSize = 11.sp,
                                        color = if (session.isAdminOrHost) AccentBlue else InkMuted,
                                        maxLines = 1,
                                    )
                                }
                            }
                        }
                    },
                    actions = {
                        if (session.isAdminOrHost) {
                            Surface(
                                color = AccentBlueSubtle,
                                shape = RoundedCornerShape(6.dp),
                                modifier = Modifier
                                    .padding(end = 4.dp)
                                    .border(1.dp, AccentBlue.copy(alpha = 0.35f), RoundedCornerShape(6.dp))
                                    .clickable { navigateToPath("/admin") },
                            ) {
                                Row(
                                    verticalAlignment = Alignment.CenterVertically,
                                    modifier = Modifier.padding(horizontal = 8.dp, vertical = 4.dp),
                                ) {
                                    Icon(
                                        painter = painterResource(R.drawable.ic_nav_admin),
                                        contentDescription = "Admin Panel",
                                        tint = AccentBlue,
                                        modifier = Modifier.size(13.dp),
                                    )
                                    Spacer(Modifier.width(4.dp))
                                    Text(
                                        text = "Admin",
                                        color = AccentBlue,
                                        fontSize = 11.sp,
                                        fontWeight = FontWeight.SemiBold,
                                    )
                                }
                            }
                        }
                        if (session.authenticated) {
                            IconButton(onClick = { navigateToPath("/notifications") }) {
                                BadgedBox(
                                    badge = {
                                        if (session.unreadNotifications > 0) {
                                            Badge(containerColor = AccentBlue) {
                                                Text(
                                                    text = if (session.unreadNotifications > 9) "9+" else session.unreadNotifications.toString(),
                                                    fontSize = 9.sp,
                                                    color = Color.White,
                                                )
                                            }
                                        }
                                    },
                                ) {
                                    Icon(
                                        painter = painterResource(R.drawable.ic_nav_bell),
                                        contentDescription = "Notifications",
                                        tint = InkMuted,
                                        modifier = Modifier.size(19.dp),
                                    )
                                }
                            }
                        }
                        IconButton(
                            onClick = {
                                errorMessage = null
                                webViewRef?.reload()
                            },
                        ) {
                            Icon(
                                painter = painterResource(R.drawable.ic_nav_refresh),
                                contentDescription = "Reload",
                                tint = InkMuted,
                                modifier = Modifier.size(19.dp),
                            )
                        }
                    },
                )
                if (loadProgress in 1..99) {
                    LinearProgressIndicator(
                        progress = { loadProgress / 100f },
                        modifier = Modifier
                            .fillMaxWidth()
                            .height(2.dp),
                        color = AccentBlue,
                        trackColor = SubtleDark,
                    )
                } else {
                    HorizontalDivider(color = BorderLine, thickness = 1.dp)
                }
            }
        },
        bottomBar = {
            if (!isAuthScreen) {
                Column(modifier = Modifier.background(SurfaceDark)) {
                    HorizontalDivider(color = BorderLine, thickness = 1.dp)
                    NavigationBar(
                        containerColor = SurfaceDark,
                        tonalElevation = 0.dp,
                        modifier = Modifier.navigationBarsPadding(),
                    ) {
                        val tabIcons = listOf(
                            R.drawable.ic_nav_home,
                            R.drawable.ic_nav_learn,
                            R.drawable.ic_nav_problems,
                            R.drawable.ic_nav_aptitude,
                        )
                        CodexingRoutes.bottomTabs.forEachIndexed { idx, tab ->
                            val selected = activeTabIdx == idx && !showMoreSheet
                            NavigationBarItem(
                                selected = selected,
                                onClick = { navigateToPath(tab.path) },
                                icon = {
                                    Icon(
                                        painter = painterResource(tabIcons[idx]),
                                        contentDescription = tab.label,
                                        modifier = Modifier.size(20.dp),
                                    )
                                },
                                label = { Text(tab.label, fontSize = 11.sp, maxLines = 1) },
                                colors = NavigationBarItemDefaults.colors(
                                    selectedIconColor = AccentBlue,
                                    selectedTextColor = AccentBlue,
                                    unselectedIconColor = InkMuted,
                                    unselectedTextColor = InkMuted,
                                    indicatorColor = AccentBlueSubtle,
                                ),
                            )
                        }
                        NavigationBarItem(
                            selected = showMoreSheet || activeTabIdx == 4,
                            onClick = { showMoreSheet = true },
                            icon = {
                                Icon(
                                    painter = painterResource(R.drawable.ic_nav_menu),
                                    contentDescription = "Manage",
                                    modifier = Modifier.size(20.dp),
                                )
                            },
                            label = {
                                Text(
                                    text = if (session.isAdminOrHost) "Manage" else "More",
                                    fontSize = 11.sp,
                                    maxLines = 1,
                                )
                            },
                            colors = NavigationBarItemDefaults.colors(
                                selectedIconColor = AccentBlue,
                                selectedTextColor = AccentBlue,
                                unselectedIconColor = InkMuted,
                                unselectedTextColor = InkMuted,
                                indicatorColor = AccentBlueSubtle,
                            ),
                        )
                    }
                }
            }
        },
    ) { innerPadding ->
        Box(
            modifier = Modifier
                .fillMaxSize()
                .padding(innerPadding)
                .background(CanvasDark),
        ) {
            AndroidView(
                modifier = Modifier.fillMaxSize(),
                factory = { ctx ->
                    val swipeLayout = SwipeRefreshLayout(ctx).apply {
                        layoutParams = ViewGroup.LayoutParams(
                            ViewGroup.LayoutParams.MATCH_PARENT,
                            ViewGroup.LayoutParams.MATCH_PARENT,
                        )
                        setColorSchemeColors(0xFF3B82F6.toInt())
                        setProgressBackgroundColorSchemeColor(0xFF18181B.toInt())
                    }

                    val webView = createConfiguredWebView(
                        ctx = ctx,
                        baseUrl = baseUrl,
                        onPageStart = { url ->
                            currentUrl = url
                            currentPath = extractPath(url)
                            errorMessage = null
                            canGoBack = webViewRef?.canGoBack() == true
                        },
                        onPageFinish = { url, title ->
                            currentUrl = url
                            currentPath = extractPath(url)
                            if (!title.isNullOrBlank()) pageTitle = title
                            isRefreshing = false
                            swipeLayout.isRefreshing = false
                            splashWebReady = true
                            canGoBack = webViewRef?.canGoBack() == true
                            CookieManager.getInstance().flush()
                            syncSessionNow()
                        },
                        onProgress = { progress ->
                            loadProgress = progress
                            if (progress >= 80) splashWebReady = true
                        },
                        onTitle = { title ->
                            if (!title.isNullOrBlank()) pageTitle = title
                        },
                        onMainFrameError = { desc ->
                            isRefreshing = false
                            swipeLayout.isRefreshing = false
                            showSplash = false
                            errorMessage = desc
                        },
                        onFileChooser = { callback, acceptTypes, allowMultiple ->
                            pendingFileCallback?.onReceiveValue(null)
                            pendingFileCallback = callback
                            val intent = Intent(Intent.ACTION_GET_CONTENT).apply {
                                addCategory(Intent.CATEGORY_OPENABLE)
                                type = "*/*"
                                val mimes = acceptTypes
                                    .map { it.trim() }
                                    .filter { it.isNotEmpty() && it.contains("/") }
                                    .toTypedArray()
                                if (mimes.isNotEmpty()) {
                                    putExtra(Intent.EXTRA_MIME_TYPES, mimes)
                                }
                                putExtra(Intent.EXTRA_ALLOW_MULTIPLE, allowMultiple)
                            }
                            try {
                                fileChooserLauncher.launch(Intent.createChooser(intent, "Select File"))
                                true
                            } catch (_: Exception) {
                                pendingFileCallback?.onReceiveValue(null)
                                pendingFileCallback = null
                                false
                            }
                        },
                        getConfiguredBaseUrl = { baseUrl },
                    )

                    swipeLayout.setOnChildScrollUpCallback { _, _ ->
                        webView.canScrollVertically(-1)
                    }
                    swipeLayout.setOnRefreshListener {
                        isRefreshing = true
                        errorMessage = null
                        webView.reload()
                    }
                    swipeLayout.addView(
                        webView,
                        ViewGroup.LayoutParams(
                            ViewGroup.LayoutParams.MATCH_PARENT,
                            ViewGroup.LayoutParams.MATCH_PARENT,
                        ),
                    )
                    webViewRef = webView
                    swipeRefreshRef = swipeLayout
                    webView.loadUrl(initialDeepLink ?: baseUrl)
                    swipeLayout
                },
                update = {
                    swipeRefreshRef?.isRefreshing = isRefreshing
                },
            )

            // Network / Render Cold-Start Recovery Overlay
            if (errorMessage != null) {
                Box(
                    modifier = Modifier
                        .fillMaxSize()
                        .background(CanvasDark)
                        .padding(24.dp),
                    contentAlignment = Alignment.Center,
                ) {
                    Column(
                        horizontalAlignment = Alignment.CenterHorizontally,
                        verticalArrangement = Arrangement.spacedBy(12.dp),
                        modifier = Modifier
                            .fillMaxWidth()
                            .clip(RoundedCornerShape(12.dp))
                            .background(SurfaceDark)
                            .border(1.dp, BorderLine, RoundedCornerShape(12.dp))
                            .padding(24.dp),
                    ) {
                        Text(
                            text = "Unable to Connect",
                            color = InkPrimary,
                            fontSize = 18.sp,
                            fontWeight = FontWeight.SemiBold,
                        )
                        Text(
                            text = "Could not load $baseUrl (${errorMessage}). Render free instances may take a few seconds to wake up.",
                            color = InkMuted,
                            fontSize = 13.sp,
                        )
                        Row(
                            horizontalArrangement = Arrangement.spacedBy(10.dp),
                            modifier = Modifier.padding(top = 8.dp),
                        ) {
                            OutlinedButton(onClick = { showServerDialog = true }) {
                                Text("Server URL", color = InkPrimary)
                            }
                            Button(
                                onClick = {
                                    errorMessage = null
                                    splashWebReady = false
                                    showSplash = true
                                    webViewRef?.loadUrl(currentUrl.ifBlank { baseUrl })
                                },
                                colors = ButtonDefaults.buttonColors(containerColor = AccentBlue),
                            ) {
                                Text("Retry", color = Color.White)
                            }
                        }
                    }
                }
            }
        }
        }

        // Full-Screen Branded Launch Video Splash Overlay
        AnimatedVisibility(
            visible = showSplash,
            enter = fadeIn(tween(120)),
            exit = fadeOut(tween(420)),
        ) {
            SplashAnimationOverlay(
                canSkip = splashCanSkip,
                slowNetworkWait = splashSlowWait,
                onSkip = { showSplash = false },
            )
        }
    }

    // More / Admin Management Sheet synced live from /api/auth/me
    if (showMoreSheet) {
        val sheetState = rememberModalBottomSheetState(skipPartiallyExpanded = true)
        ModalBottomSheet(
            onDismissRequest = { showMoreSheet = false },
            sheetState = sheetState,
            containerColor = SurfaceDark,
            contentColor = InkPrimary,
        ) {
            LazyColumn(
                modifier = Modifier
                    .fillMaxWidth()
                    .navigationBarsPadding(),
                contentPadding = PaddingValues(horizontal = 16.dp, vertical = 8.dp),
                verticalArrangement = Arrangement.spacedBy(16.dp),
            ) {
                item {
                    Surface(
                        color = ElevatedDark,
                        shape = RoundedCornerShape(12.dp),
                        modifier = Modifier
                            .fillMaxWidth()
                            .border(1.dp, BorderLine, RoundedCornerShape(12.dp)),
                    ) {
                        Row(
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.SpaceBetween,
                            modifier = Modifier.padding(14.dp),
                        ) {
                            Row(
                                verticalAlignment = Alignment.CenterVertically,
                                horizontalArrangement = Arrangement.spacedBy(12.dp),
                                modifier = Modifier.weight(1f),
                            ) {
                                Box(
                                    modifier = Modifier
                                        .size(38.dp)
                                        .clip(CircleShape)
                                        .background(AccentBlue),
                                    contentAlignment = Alignment.Center,
                                ) {
                                    Text(
                                        text = if (session.authenticated) session.initials else "CC",
                                        color = Color.White,
                                        fontWeight = FontWeight.Bold,
                                        fontSize = 13.sp,
                                    )
                                }
                                Column {
                                    Text(
                                        text = if (session.authenticated) session.fullName else "Guest Session",
                                        color = InkPrimary,
                                        fontWeight = FontWeight.SemiBold,
                                        fontSize = 14.sp,
                                    )
                                    Text(
                                        text = if (session.authenticated) {
                                            "${session.role} · ${session.totalXp} XP · ${session.currentStreak}d streak"
                                        } else {
                                            "Sign in to sync courses, problems & admin tools"
                                        },
                                        color = InkMuted,
                                        fontSize = 12.sp,
                                    )
                                }
                            }
                            TextButton(
                                onClick = {
                                    showMoreSheet = false
                                    navigateToPath(if (session.authenticated) "/profile" else "/login")
                                },
                            ) {
                                Text(
                                    text = if (session.authenticated) "Profile" else "Sign In",
                                    color = AccentBlue,
                                )
                            }
                        }
                    }
                }

                if (session.isAdminOrHost) {
                    item {
                        Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                            Text(
                                text = "ADMIN PANEL & APTITUDE MANAGEMENT",
                                color = AccentBlue,
                                fontSize = 11.sp,
                                fontWeight = FontWeight.Bold,
                                letterSpacing = 0.8.sp,
                            )
                            ShortcutGrid(
                                items = CodexingRoutes.adminShortcuts,
                                currentPath = currentPath,
                                highlightBorder = true,
                                onSelect = { path ->
                                    showMoreSheet = false
                                    navigateToPath(path)
                                },
                            )
                        }
                    }
                }

                item {
                    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                        Text(
                            text = "WORKSPACE",
                            color = InkFaint,
                            fontSize = 11.sp,
                            fontWeight = FontWeight.Bold,
                            letterSpacing = 0.8.sp,
                        )
                        ShortcutGrid(
                            items = CodexingRoutes.workspaceShortcuts,
                            currentPath = currentPath,
                            highlightBorder = false,
                            onSelect = { path ->
                                showMoreSheet = false
                                navigateToPath(path)
                            },
                        )
                    }
                }

                item {
                    HorizontalDivider(color = BorderLine)
                    Row(
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically,
                        modifier = Modifier
                            .fillMaxWidth()
                            .padding(vertical = 8.dp),
                    ) {
                        Column(modifier = Modifier.weight(1f)) {
                            Text("Connected Server", color = InkPrimary, fontSize = 13.sp, fontWeight = FontWeight.Medium)
                            Text(baseUrl, color = InkMuted, fontSize = 11.sp, maxLines = 1, overflow = TextOverflow.Ellipsis)
                        }
                        TextButton(onClick = { showServerDialog = true }) {
                            Text("Change", color = AccentBlue)
                        }
                    }
                    Spacer(Modifier.height(12.dp))
                }
            }
        }
    }

    // Server Environment Switcher Dialog (Production Render URL vs Local Staging)
    if (showServerDialog) {
        var urlInput by remember(baseUrl) { mutableStateOf(baseUrl) }
        AlertDialog(
            onDismissRequest = { showServerDialog = false },
            containerColor = SurfaceDark,
            titleContentColor = InkPrimary,
            textContentColor = InkMuted,
            title = { Text("Server Endpoint") },
            text = {
                Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                    Text(
                        text = "Choose live Render production or a local test server. Content stays synchronized with the website database.",
                        fontSize = 12.sp,
                    )
                    OutlinedTextField(
                        value = urlInput,
                        onValueChange = { urlInput = it },
                        singleLine = true,
                        label = { Text("Base URL") },
                    )
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        TextButton(onClick = { urlInput = CodexingRoutes.PRODUCTION_URL }) {
                            Text("Production", color = AccentBlue, fontSize = 12.sp)
                        }
                        TextButton(onClick = { urlInput = CodexingRoutes.LOCAL_EMULATOR_URL }) {
                            Text("Local Emulator (10.0.2.2)", color = InkMuted, fontSize = 12.sp)
                        }
                    }
                }
            },
            confirmButton = {
                Button(
                    onClick = {
                        val updated = serverPrefs.setBaseUrl(urlInput)
                        baseUrl = updated
                        errorMessage = null
                        splashWebReady = false
                        showServerDialog = false
                        showMoreSheet = false
                        showSplash = true
                        webViewRef?.loadUrl(updated)
                        syncSessionNow()
                    },
                    colors = ButtonDefaults.buttonColors(containerColor = AccentBlue),
                ) {
                    Text("Connect", color = Color.White)
                }
            },
            dismissButton = {
                TextButton(onClick = { showServerDialog = false }) {
                    Text("Cancel", color = InkMuted)
                }
            },
        )
    }
}

@Composable
private fun ShortcutGrid(
    items: List<NavShortcut>,
    currentPath: String,
    highlightBorder: Boolean,
    onSelect: (String) -> Unit,
) {
    val rows = (items.size + 1) / 2
    val gridHeight = (rows * 68).dp
    LazyVerticalGrid(
        columns = GridCells.Fixed(2),
        userScrollEnabled = false,
        horizontalArrangement = Arrangement.spacedBy(8.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp),
        modifier = Modifier
            .fillMaxWidth()
            .height(gridHeight),
    ) {
        items(items) { item ->
            val isActive = currentPath == item.path || currentPath.startsWith("${item.path}/")
            val borderCol = when {
                isActive -> AccentBlue
                highlightBorder -> AccentBlue.copy(alpha = 0.28f)
                else -> BorderLine
            }
            Column(
                modifier = Modifier
                    .fillMaxWidth()
                    .height(60.dp)
                    .clip(RoundedCornerShape(10.dp))
                    .background(if (isActive) AccentBlueSubtle else ElevatedDark)
                    .border(1.dp, borderCol, RoundedCornerShape(10.dp))
                    .clickable { onSelect(item.path) }
                    .padding(horizontal = 12.dp, vertical = 9.dp),
                verticalArrangement = Arrangement.Center,
            ) {
                Text(
                    text = item.label,
                    color = if (isActive) AccentBlue else InkPrimary,
                    fontSize = 12.sp,
                    fontWeight = FontWeight.SemiBold,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis,
                )
                if (item.subtitle.isNotBlank()) {
                    Text(
                        text = item.subtitle,
                        color = InkMuted,
                        fontSize = 10.sp,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis,
                    )
                }
            }
        }
    }
}

@Composable
private fun SplashAnimationOverlay(
    canSkip: Boolean,
    slowNetworkWait: Boolean,
    onSkip: () -> Unit,
) {
    var videoRendered by remember { mutableStateOf(false) }
    val mediaPlayerHolder = remember { mutableStateOf<MediaPlayer?>(null) }
    val surfaceHolder = remember { mutableStateOf<Surface?>(null) }

    fun releasePlayer() {
        mediaPlayerHolder.value?.let { mp ->
            try {
                if (mp.isPlaying) mp.stop()
            } catch (_: Exception) {
            }
            try {
                mp.release()
            } catch (_: Exception) {
            }
        }
        mediaPlayerHolder.value = null
        try {
            surfaceHolder.value?.release()
        } catch (_: Exception) {
        }
        surfaceHolder.value = null
    }

    DisposableEffect(Unit) {
        onDispose { releasePlayer() }
    }

    Box(
        modifier = Modifier
            .fillMaxSize()
            .background(Color(0xFF010101)),
    ) {
        // Crisp borderless Codexing emblem underneath prevents any blank flash before frame 0 decodes
        Image(
            painter = painterResource(R.drawable.codexing_logo),
            contentDescription = "Codexing",
            contentScale = ContentScale.Fit,
            modifier = Modifier
                .align(Alignment.Center)
                .size(144.dp)
                .clip(RoundedCornerShape(28.dp)),
        )

        AndroidView(
            modifier = Modifier.fillMaxSize(),
            factory = { ctx ->
                TextureView(ctx).apply {
                    isOpaque = false
                    surfaceTextureListener = object : TextureView.SurfaceTextureListener {
                        private var videoWidth = 720
                        private var videoHeight = 1280

                        override fun onSurfaceTextureAvailable(
                            surfaceTexture: SurfaceTexture,
                            width: Int,
                            height: Int,
                        ) {
                            releasePlayer()
                            applySplashVideoMatrix(this@apply, width, height, videoWidth, videoHeight)
                            val surface = Surface(surfaceTexture)
                            surfaceHolder.value = surface
                            val videoUri = Uri.parse("android.resource://${ctx.packageName}/${R.raw.loading_animation}")
                            val mp = MediaPlayer()
                            mediaPlayerHolder.value = mp
                            try {
                                mp.setDataSource(ctx, videoUri)
                                mp.setSurface(surface)
                                mp.isLooping = true
                                mp.setVolume(0f, 0f)
                                mp.setOnVideoSizeChangedListener { _, vw, vh ->
                                    if (vw > 0 && vh > 0) {
                                        videoWidth = vw
                                        videoHeight = vh
                                        applySplashVideoMatrix(
                                            this@apply,
                                            this@apply.width,
                                            this@apply.height,
                                            vw,
                                            vh,
                                        )
                                    }
                                }
                                mp.setOnInfoListener { _, what, _ ->
                                    if (what == MediaPlayer.MEDIA_INFO_VIDEO_RENDERING_START) {
                                        videoRendered = true
                                    }
                                    false
                                }
                                mp.setOnPreparedListener { prepared ->
                                    val vw = prepared.videoWidth.takeIf { it > 0 } ?: videoWidth
                                    val vh = prepared.videoHeight.takeIf { it > 0 } ?: videoHeight
                                    applySplashVideoMatrix(
                                        this@apply,
                                        this@apply.width,
                                        this@apply.height,
                                        vw,
                                        vh,
                                    )
                                    prepared.start()
                                }
                                mp.setOnErrorListener { _, _, _ ->
                                    videoRendered = false
                                    true
                                }
                                mp.prepareAsync()
                            } catch (_: Exception) {
                                releasePlayer()
                            }
                        }

                        override fun onSurfaceTextureSizeChanged(
                            surface: SurfaceTexture,
                            width: Int,
                            height: Int,
                        ) {
                            applySplashVideoMatrix(this@apply, width, height, videoWidth, videoHeight)
                        }

                        override fun onSurfaceTextureDestroyed(surface: SurfaceTexture): Boolean {
                            releasePlayer()
                            return true
                        }

                        override fun onSurfaceTextureUpdated(surface: SurfaceTexture) {
                            if (!videoRendered) {
                                videoRendered = true
                            }
                        }
                    }
                }
            },
            update = { tv ->
                tv.alpha = if (videoRendered) 1f else 0f
            },
        )

        AnimatedVisibility(
            visible = slowNetworkWait,
            enter = fadeIn(tween(300)),
            exit = fadeOut(tween(200)),
            modifier = Modifier
                .align(Alignment.BottomCenter)
                .navigationBarsPadding()
                .padding(bottom = 36.dp),
        ) {
            Surface(
                color = Color(0xCC11162A),
                shape = RoundedCornerShape(999.dp),
                modifier = Modifier.border(1.dp, Color(0x33FFFFFF), RoundedCornerShape(999.dp)),
            ) {
                Row(
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                    modifier = Modifier.padding(horizontal = 14.dp, vertical = 7.dp),
                ) {
                    CircularProgressIndicator(
                        modifier = Modifier.size(13.dp),
                        strokeWidth = 1.8.dp,
                        color = AccentBlue,
                    )
                    Text(
                        text = "Waking workspace...",
                        color = InkPrimary.copy(alpha = 0.88f),
                        fontSize = 12.sp,
                        fontWeight = FontWeight.Medium,
                    )
                }
            }
        }

        AnimatedVisibility(
            visible = canSkip,
            enter = fadeIn(tween(300)),
            exit = fadeOut(tween(150)),
            modifier = Modifier
                .align(Alignment.BottomEnd)
                .navigationBarsPadding()
                .padding(end = 20.dp, bottom = 32.dp),
        ) {
            Surface(
                color = Color(0x8811162A),
                shape = RoundedCornerShape(999.dp),
                modifier = Modifier
                    .border(1.dp, Color(0x28FFFFFF), RoundedCornerShape(999.dp))
                    .clip(RoundedCornerShape(999.dp))
                    .clickable(onClick = onSkip),
            ) {
                Text(
                    text = "Skip",
                    color = InkPrimary.copy(alpha = 0.78f),
                    fontSize = 11.sp,
                    fontWeight = FontWeight.Medium,
                    modifier = Modifier.padding(horizontal = 12.dp, vertical = 6.dp),
                )
            }
        }
    }
}

private fun applySplashVideoMatrix(
    textureView: TextureView,
    viewWidth: Int,
    viewHeight: Int,
    videoWidth: Int,
    videoHeight: Int,
) {
    if (viewWidth <= 0 || viewHeight <= 0 || videoWidth <= 0 || videoHeight <= 0) return
    val viewAspect = viewWidth.toFloat() / viewHeight.toFloat()
    val videoAspect = videoWidth.toFloat() / videoHeight.toFloat()
    val scaleX: Float
    val scaleY: Float
    if (viewAspect > 0.85f || videoAspect > viewAspect) {
        // Fit width cleanly in landscape/tablets, or center-crop left/right in tall portrait phones
        scaleX = videoAspect / viewAspect
        scaleY = 1f
    } else {
        scaleX = 1f
        scaleY = viewAspect / videoAspect
    }
    val matrix = Matrix().apply {
        setScale(scaleX, scaleY, viewWidth / 2f, viewHeight / 2f)
    }
    textureView.setTransform(matrix)
}

private fun extractPath(url: String): String {
    return try {
        val parsed = URI(url)
        val p = parsed.path
        if (p.isNullOrBlank()) "/" else p
    } catch (_: Exception) {
        "/"
    }
}

@SuppressLint("SetJavaScriptEnabled")
private fun createConfiguredWebView(
    ctx: Context,
    baseUrl: String,
    onPageStart: (String) -> Unit,
    onPageFinish: (String, String?) -> Unit,
    onProgress: (Int) -> Unit,
    onTitle: (String?) -> Unit,
    onMainFrameError: (String) -> Unit,
    onFileChooser: (ValueCallback<Array<Uri>>, Array<String>, Boolean) -> Boolean,
    getConfiguredBaseUrl: () -> String,
): WebView {
    val cookieManager = CookieManager.getInstance()
    cookieManager.setAcceptCookie(true)

    return WebView(ctx).apply {
        setBackgroundColor(0xFF09090B.toInt())
        cookieManager.setAcceptThirdPartyCookies(this, true)

        settings.apply {
            javaScriptEnabled = true
            domStorageEnabled = true
            useWideViewPort = true
            loadWithOverviewMode = true
            setSupportZoom(true)
            builtInZoomControls = true
            displayZoomControls = false
            allowFileAccess = false
            allowContentAccess = true
            mixedContentMode = WebSettings.MIXED_CONTENT_NEVER_ALLOW
            userAgentString = "$userAgentString CodexingAndroid/1.0"
        }

        addJavascriptInterface(BlobDownloadBridge(ctx), "CodexingAndroidBridge")

        webViewClient = object : WebViewClient() {
            override fun shouldOverrideUrlLoading(view: WebView?, request: WebResourceRequest?): Boolean {
                val url = request?.url?.toString() ?: return false
                if (url.startsWith("http://") || url.startsWith("https://")) {
                    if (CodexingRoutes.isAllowedInAppUrl(url, getConfiguredBaseUrl())) {
                        return false
                    }
                    try {
                        ctx.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(url)))
                    } catch (_: Exception) {}
                    return true
                }
                return try {
                    ctx.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(url)))
                    true
                } catch (_: Exception) {
                    true
                }
            }

            override fun onPageStarted(view: WebView?, url: String?, favicon: Bitmap?) {
                if (!url.isNullOrBlank()) onPageStart(url)
            }

            override fun onPageFinished(view: WebView?, url: String?) {
                val resolvedUrl = url ?: baseUrl
                // Inject helper for client-side blob: downloads cleanly
                view?.evaluateJavascript(
                    """
                    (function(){
                      if (window.__ccAndroidBlobHook) return;
                      window.__ccAndroidBlobHook = true;
                      document.documentElement.dataset.codexingAndroid = '1';
                      document.addEventListener('click', function(ev) {
                        var a = ev.target && ev.target.closest ? ev.target.closest('a[download], a[href^="blob:"]') : null;
                        if (!a || !a.href || a.href.indexOf('blob:') !== 0) return;
                        ev.preventDefault();
                        fetch(a.href).then(function(r){ return r.blob(); }).then(function(blob){
                          var fr = new FileReader();
                          fr.onloadend = function(){
                            if (window.CodexingAndroidBridge) {
                              window.CodexingAndroidBridge.saveBase64File(fr.result, a.getAttribute('download') || 'codexing_export.dat', blob.type || 'application/octet-stream');
                            }
                          };
                          fr.readAsDataURL(blob);
                        });
                      }, true);
                    })();
                    """.trimIndent(),
                    null,
                )
                onPageFinish(resolvedUrl, view?.title)
            }

            override fun onReceivedError(view: WebView?, request: WebResourceRequest?, error: WebResourceError?) {
                if (request?.isForMainFrame == true) {
                    val desc = error?.description?.toString()?.ifBlank { "Network error" } ?: "Network error"
                    onMainFrameError(desc)
                }
            }
        }

        webChromeClient = object : WebChromeClient() {
            override fun onProgressChanged(view: WebView?, newProgress: Int) {
                onProgress(newProgress)
            }

            override fun onReceivedTitle(view: WebView?, title: String?) {
                onTitle(title)
            }

            override fun onShowFileChooser(
                webView: WebView?,
                filePathCallback: ValueCallback<Array<Uri>>?,
                fileChooserParams: FileChooserParams?,
            ): Boolean {
                if (filePathCallback == null) return false
                val accept = fileChooserParams?.acceptTypes ?: emptyArray()
                val multi = fileChooserParams?.mode == FileChooserParams.MODE_OPEN_MULTIPLE
                return onFileChooser(filePathCallback, accept, multi)
            }
        }

        setDownloadListener(
            DownloadListener { url, userAgent, contentDisposition, mimetype, _ ->
                try {
                    if (url.startsWith("data:")) {
                        val fileName = URLUtil.guessFileName(url, contentDisposition, mimetype)
                        BlobDownloadBridge(ctx).saveBase64File(url, fileName, mimetype ?: "application/octet-stream")
                        return@DownloadListener
                    }
                    val req = DownloadManager.Request(Uri.parse(url))
                    val cookies = CookieManager.getInstance().getCookie(url)
                    if (!cookies.isNullOrBlank()) {
                        req.addRequestHeader("Cookie", cookies)
                    }
                    if (!userAgent.isNullOrBlank()) {
                        req.addRequestHeader("User-Agent", userAgent)
                    }
                    val fileName = URLUtil.guessFileName(url, contentDisposition, mimetype)
                    req.setTitle(fileName)
                    req.setDescription("Downloading from Codexing")
                    req.setNotificationVisibility(DownloadManager.Request.VISIBILITY_VISIBLE_NOTIFY_COMPLETED)
                    req.setDestinationInExternalPublicDir(Environment.DIRECTORY_DOWNLOADS, fileName)
                    val dm = ctx.getSystemService(Context.DOWNLOAD_SERVICE) as DownloadManager
                    dm.enqueue(req)
                    Toast.makeText(ctx, "Downloading $fileName...", Toast.LENGTH_SHORT).show()
                } catch (_: Exception) {
                    try {
                        ctx.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(url)))
                    } catch (_: Exception) {
                        Toast.makeText(ctx, "Download unavailable.", Toast.LENGTH_SHORT).show()
                    }
                }
            },
        )
    }
}
