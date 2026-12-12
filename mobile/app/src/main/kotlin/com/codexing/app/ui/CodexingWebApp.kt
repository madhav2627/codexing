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
import androidx.compose.animation.core.FastOutSlowInEasing
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.tween
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.scaleOut
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.SideEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalView
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.viewinterop.AndroidView
import androidx.core.view.WindowCompat
import androidx.swiperefreshlayout.widget.SwipeRefreshLayout
import com.codexing.app.R
import com.codexing.app.data.CodexingRoutes
import com.codexing.app.data.CodexingServerPrefs
import com.codexing.app.ui.theme.AccentBlue
import com.codexing.app.ui.theme.BorderLine
import com.codexing.app.ui.theme.CanvasDark
import com.codexing.app.ui.theme.InkMuted
import com.codexing.app.ui.theme.InkPrimary
import com.codexing.app.ui.theme.SurfaceDark
import kotlinx.coroutines.delay
import java.io.File
import java.io.FileOutputStream
import java.net.URI

private class BlobDownloadBridge(
    private val context: Context,
    private val onWebThemeChanged: (Boolean) -> Unit = {},
) {
    @JavascriptInterface
    fun reportTheme(isDark: Boolean) {
        (context as? Activity)?.runOnUiThread {
            onWebThemeChanged(isDark)
        }
    }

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

@Composable
fun CodexingWebApp(initialDeepLink: String? = null) {
    val context = LocalContext.current
    val view = LocalView.current
    val serverPrefs = remember { CodexingServerPrefs(context) }

    var baseUrl by remember { mutableStateOf(serverPrefs.getBaseUrl()) }
    var webViewRef by remember { mutableStateOf<WebView?>(null) }
    var swipeRefreshRef by remember { mutableStateOf<SwipeRefreshLayout?>(null) }

    var currentUrl by remember { mutableStateOf(initialDeepLink ?: baseUrl) }
    var loadProgress by remember { mutableIntStateOf(0) }
    var isRefreshing by remember { mutableStateOf(false) }
    var isWebDarkTheme by remember { mutableStateOf(true) }
    var showSplash by remember { mutableStateOf(true) }
    var splashAnimCompleted by remember { mutableStateOf(false) }
    var splashWebReady by remember { mutableStateOf(false) }
    var splashSlowWait by remember { mutableStateOf(false) }
    var errorMessage by remember { mutableStateOf<String?>(null) }
    var canGoBack by remember { mutableStateOf(false) }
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

    LaunchedEffect(showSplash) {
        if (showSplash) {
            splashAnimCompleted = false
            splashSlowWait = false
            // Fallback guarantee in case MediaPlayer completion callback delays on older hardware
            delay(2850L)
            splashAnimCompleted = true
            if (!splashWebReady && errorMessage == null) {
                splashSlowWait = true
                delay(10000L)
                if (showSplash && !splashWebReady) {
                    showSplash = false
                }
            }
        }
    }

    LaunchedEffect(splashAnimCompleted, splashWebReady, errorMessage) {
        if (showSplash && (errorMessage != null || (splashAnimCompleted && splashWebReady))) {
            showSplash = false
        }
    }

    LaunchedEffect(initialDeepLink) {
        if (!initialDeepLink.isNullOrBlank()) {
            webViewRef?.loadUrl(initialDeepLink)
        }
    }

    BackHandler(enabled = canGoBack) {
        if (webViewRef?.canGoBack() == true) {
            webViewRef?.goBack()
        }
    }

    val pageBackground = if (isWebDarkTheme) CanvasDark else Color(0xFFFAFAFA)

    SideEffect {
        val window = (context as? Activity)?.window ?: return@SideEffect
        val insets = WindowCompat.getInsetsController(window, view)
        val useLightSystemIcons = !showSplash && !isWebDarkTheme
        insets.isAppearanceLightStatusBars = useLightSystemIcons
        insets.isAppearanceLightNavigationBars = useLightSystemIcons
    }

    Box(
        modifier = Modifier
            .fillMaxSize()
            .background(pageBackground),
    ) {
        Column(
            modifier = Modifier
                .fillMaxSize()
                .statusBarsPadding()
                .navigationBarsPadding(),
        ) {
            Box(
                modifier = Modifier
                    .weight(1f)
                    .fillMaxWidth()
                    .background(pageBackground),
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
                                errorMessage = null
                                canGoBack = webViewRef?.canGoBack() == true
                            },
                            onPageFinish = { url ->
                                currentUrl = url
                                isRefreshing = false
                                swipeLayout.isRefreshing = false
                                splashWebReady = true
                                canGoBack = webViewRef?.canGoBack() == true
                                CookieManager.getInstance().flush()
                            },
                            onProgress = { progress ->
                                loadProgress = progress
                                if (progress >= 80) splashWebReady = true
                            },
                            onWebThemeChanged = { isDark ->
                                isWebDarkTheme = isDark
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
                    update = { swipeLayout ->
                        swipeLayout.isRefreshing = isRefreshing
                        swipeLayout.setProgressBackgroundColorSchemeColor(
                            if (isWebDarkTheme) 0xFF18181B.toInt() else 0xFFFFFFFF.toInt(),
                        )
                        webViewRef?.setBackgroundColor(
                            if (isWebDarkTheme) 0xFF09090B.toInt() else 0xFFFAFAFA.toInt(),
                        )
                    },
                )

                // Ultra-thin loading indicator without taking header bar space
                if (loadProgress in 1..99) {
                    LinearProgressIndicator(
                        progress = { loadProgress / 100f },
                        modifier = Modifier
                            .align(Alignment.TopCenter)
                            .fillMaxWidth()
                            .height(2.dp),
                        color = AccentBlue,
                        trackColor = Color.Transparent,
                    )
                }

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

        // Native Full-Screen Branded Launch Animation Overlay (no Skip button, smooth dissolve exit)
        AnimatedVisibility(
            visible = showSplash,
            enter = fadeIn(tween(50)),
            exit = fadeOut(tween(420, easing = FastOutSlowInEasing)) +
                scaleOut(targetScale = 1.04f, animationSpec = tween(420, easing = FastOutSlowInEasing)),
        ) {
            SplashAnimationOverlay(
                slowNetworkWait = splashSlowWait,
                onAnimationComplete = { splashAnimCompleted = true },
            )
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
                        showSplash = true
                        webViewRef?.loadUrl(updated)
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
private fun SplashAnimationOverlay(
    slowNetworkWait: Boolean,
    onAnimationComplete: () -> Unit,
) {
    var videoRendered by remember { mutableStateOf(false) }
    var videoFailed by remember { mutableStateOf(false) }
    val videoAlpha by animateFloatAsState(
        targetValue = if (videoRendered) 1f else 0f,
        animationSpec = tween(durationMillis = 90),
        label = "splashVideoAlpha",
    )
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
        // Fallback mark only if device hardware decoder cannot render MP4
        if (videoFailed) {
            Image(
                painter = painterResource(R.drawable.codexing_logo),
                contentDescription = "Codexing",
                contentScale = ContentScale.Fit,
                modifier = Modifier
                    .align(Alignment.Center)
                    .size(144.dp)
                    .clip(RoundedCornerShape(28.dp)),
            )
        }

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
                                mp.isLooping = false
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
                                mp.setOnCompletionListener {
                                    onAnimationComplete()
                                }
                                mp.setOnErrorListener { _, _, _ ->
                                    videoRendered = false
                                    videoFailed = true
                                    onAnimationComplete()
                                    true
                                }
                                mp.prepareAsync()
                            } catch (_: Exception) {
                                videoFailed = true
                                onAnimationComplete()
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
                tv.alpha = videoAlpha
            },
        )

        // Subtle minimal progress hairline only if server wake-up continues past animation end
        AnimatedVisibility(
            visible = slowNetworkWait,
            enter = fadeIn(tween(350)),
            exit = fadeOut(tween(200)),
            modifier = Modifier
                .align(Alignment.BottomCenter)
                .navigationBarsPadding()
                .padding(bottom = 52.dp),
        ) {
            LinearProgressIndicator(
                modifier = Modifier
                    .width(108.dp)
                    .height(2.5.dp)
                    .clip(RoundedCornerShape(999.dp)),
                color = AccentBlue.copy(alpha = 0.85f),
                trackColor = Color(0x26FFFFFF),
            )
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

@SuppressLint("SetJavaScriptEnabled")
private fun createConfiguredWebView(
    ctx: Context,
    baseUrl: String,
    onPageStart: (String) -> Unit,
    onPageFinish: (String) -> Unit,
    onProgress: (Int) -> Unit,
    onWebThemeChanged: (Boolean) -> Unit,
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

        addJavascriptInterface(BlobDownloadBridge(ctx, onWebThemeChanged), "CodexingAndroidBridge")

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
                // Sync light/dark theme dynamically and support blob: downloads
                view?.evaluateJavascript(
                    """
                    (function(){
                      function reportCurrentTheme() {
                        if (window.CodexingAndroidBridge && window.CodexingAndroidBridge.reportTheme) {
                          window.CodexingAndroidBridge.reportTheme(document.documentElement.classList.contains('dark'));
                        }
                      }
                      var stalePad = document.getElementById('__ccAndroidFooterPad');
                      if (stalePad) stalePad.remove();
                      reportCurrentTheme();
                      if (!window.__ccAndroidBlobHook) {
                        window.__ccAndroidBlobHook = true;
                        document.documentElement.dataset.codexingAndroid = '1';
                        try {
                          new MutationObserver(function() {
                            reportCurrentTheme();
                          }).observe(document.documentElement, { attributes: true, attributeFilter: ['class'] });
                        } catch (e) {}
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
                      }
                    })();
                    """.trimIndent(),
                    null,
                )
                onPageFinish(resolvedUrl)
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
