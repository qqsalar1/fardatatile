package ir.fardatatile.app;

import android.annotation.SuppressLint;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.graphics.Bitmap;
import android.net.ConnectivityManager;
import android.net.NetworkCapabilities;
import android.net.Uri;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.view.View;
import android.webkit.JavascriptInterface;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.ProgressBar;
import android.widget.TextView;
import android.widget.Toast;

import androidx.activity.OnBackPressedCallback;
import androidx.appcompat.app.AppCompatActivity;
import androidx.core.content.FileProvider;
import androidx.core.splashscreen.SplashScreen;
import androidx.swiperefreshlayout.widget.SwipeRefreshLayout;

import java.io.File;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class MainActivity extends AppCompatActivity {
    static final String HOME = "https://fardatatile.ir/";
    WebView web;
    SwipeRefreshLayout swipe;
    ProgressBar progress;
    View offline;
    TextView banner;
    boolean firstLoadDone = false;
    boolean mainFrameError = false;
    long lastBack = 0;
    final ExecutorService io = Executors.newSingleThreadExecutor();
    final Handler ui = new Handler(Looper.getMainLooper());

    static boolean isOurs(Uri u) {
        if (u == null || u.getHost() == null) return false;
        String h = u.getHost();
        return "https".equals(u.getScheme()) && (h.equals("fardatatile.ir") || h.equals("www.fardatatile.ir"));
    }

    boolean online() {
        ConnectivityManager cm = (ConnectivityManager) getSystemService(CONNECTIVITY_SERVICE);
        if (cm == null) return true;
        NetworkCapabilities nc = cm.getNetworkCapabilities(cm.getActiveNetwork());
        return nc != null && nc.hasCapability(NetworkCapabilities.NET_CAPABILITY_INTERNET);
    }

    @SuppressLint({"SetJavaScriptEnabled", "AddJavascriptInterface"})
    @Override
    protected void onCreate(Bundle savedInstanceState) {
        SplashScreen splash = SplashScreen.installSplashScreen(this);
        super.onCreate(savedInstanceState);
        splash.setKeepOnScreenCondition(() -> !firstLoadDone);
        ui.postDelayed(() -> firstLoadDone = true, 2500);
        setContentView(R.layout.activity_main);
        web = findViewById(R.id.web);
        swipe = findViewById(R.id.swipe);
        progress = findViewById(R.id.progress);
        offline = findViewById(R.id.offline);
        banner = findViewById(R.id.banner);

        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setDatabaseEnabled(true);
        s.setAllowFileAccess(false);
        s.setAllowContentAccess(false);
        s.setMediaPlaybackRequiresUserGesture(true);
        s.setTextZoom(100);
        s.setUserAgentString(s.getUserAgentString() + " FardaTatileApp/" + BuildConfigLite.VERSION);
        web.setOverScrollMode(View.OVER_SCROLL_NEVER);
        web.addJavascriptInterface(new Bridge(), "FTApp");

        swipe.setColorSchemeResources(R.color.brand);
        swipe.setOnChildScrollUpCallback((parent, child) -> web.getScrollY() > 0);
        swipe.setOnRefreshListener(this::reload);
        findViewById(R.id.retry).setOnClickListener(v -> reload());

        web.setWebChromeClient(new WebChromeClient() {
            @Override public void onProgressChanged(WebView view, int p) {
                progress.setProgress(p);
                progress.setVisibility(p < 100 ? View.VISIBLE : View.GONE);
            }
        });
        web.setWebViewClient(new WebViewClient() {
            @Override public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest req) {
                Uri u = req.getUrl();
                if (isOurs(u)) return false;
                openExternal(u);
                return true;
            }
            @Override public void onPageStarted(WebView view, String url, Bitmap favicon) { mainFrameError = false; }
            @Override public void onPageFinished(WebView view, String url) {
                swipe.setRefreshing(false);
                firstLoadDone = true;
                if (!mainFrameError) offline.setVisibility(View.GONE);
            }
            @Override public void onReceivedError(WebView view, WebResourceRequest req, WebResourceError err) {
                if (!req.isForMainFrame()) return;
                mainFrameError = true;
                swipe.setRefreshing(false);
                firstLoadDone = true;
                // try the cached copy before showing the offline screen
                if (view.getSettings().getCacheMode() != WebSettings.LOAD_CACHE_ONLY) {
                    view.getSettings().setCacheMode(WebSettings.LOAD_CACHE_ONLY);
                    banner.setVisibility(View.VISIBLE);
                    view.loadUrl(req.getUrl().toString());
                } else {
                    offline.setVisibility(View.VISIBLE);
                }
            }
        });

        getOnBackPressedDispatcher().addCallback(this, new OnBackPressedCallback(true) {
            @Override public void handleOnBackPressed() {
                if (offline.getVisibility() == View.VISIBLE && web.canGoBack()) { offline.setVisibility(View.GONE); }
                if (web.canGoBack()) { web.goBack(); return; }
                long now = System.currentTimeMillis();
                if (now - lastBack < 2000) { finish(); return; }
                lastBack = now;
                Toast.makeText(MainActivity.this, R.string.exit_hint, Toast.LENGTH_SHORT).show();
            }
        });

        if (savedInstanceState != null) web.restoreState(savedInstanceState);
        else load(startUrl(getIntent()));
    }

    String startUrl(Intent i) {
        Uri d = i != null ? i.getData() : null;
        return (d != null && isOurs(d)) ? d.toString() : HOME;
    }

    void load(String url) {
        boolean on = online();
        web.getSettings().setCacheMode(on ? WebSettings.LOAD_DEFAULT : WebSettings.LOAD_CACHE_ELSE_NETWORK);
        banner.setVisibility(on ? View.GONE : View.VISIBLE);
        offline.setVisibility(View.GONE);
        web.loadUrl(url);
    }

    void reload() {
        String u = web.getUrl();
        load(u == null || u.startsWith("about:") ? HOME : u);
    }

    @Override protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        load(startUrl(intent));
    }

    @Override protected void onSaveInstanceState(Bundle out) {
        super.onSaveInstanceState(out);
        web.saveState(out);
    }

    @Override protected void onResume() {
        super.onResume();
        web.onResume();
        // a fresh look every time the app comes back, since statuses change during the evening
        if (firstLoadDone && online() && banner.getVisibility() == View.VISIBLE) reload();
    }

    @Override protected void onPause() { web.onPause(); super.onPause(); }

    void openExternal(Uri u) {
        try {
            String sc = u.getScheme();
            if ("intent".equals(sc)) return;
            startActivity(new Intent(Intent.ACTION_VIEW, u).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
        } catch (ActivityNotFoundException ignored) { }
    }

    void shareNow(String text, Uri img) {
        Intent send = new Intent(Intent.ACTION_SEND);
        send.putExtra(Intent.EXTRA_TEXT, text);
        if (img != null) {
            send.setType("image/png");
            send.putExtra(Intent.EXTRA_STREAM, img);
            send.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
        } else {
            send.setType("text/plain");
        }
        startActivity(Intent.createChooser(send, getString(R.string.share_via)));
    }

    class Bridge {
        @JavascriptInterface public String version() { return BuildConfigLite.VERSION; }

        @JavascriptInterface public void share(String text, String url, String imgUrl) {
            final String body = (text == null ? "" : text) + (url == null || url.isEmpty() ? "" : "\n" + url);
            Uri iu = imgUrl == null ? null : Uri.parse(imgUrl);
            if (iu == null || !isOurs(iu)) { ui.post(() -> shareNow(body, null)); return; }
            io.execute(() -> {
                Uri out = null;
                try {
                    File dir = new File(getCacheDir(), "share");
                    if (!dir.exists()) dir.mkdirs();
                    File f = new File(dir, "fardatatile.png");
                    HttpURLConnection c = (HttpURLConnection) new URL(imgUrl).openConnection();
                    c.setConnectTimeout(8000); c.setReadTimeout(8000);
                    try (InputStream in = c.getInputStream(); FileOutputStream fo = new FileOutputStream(f)) {
                        byte[] b = new byte[16384]; int n;
                        while ((n = in.read(b)) > 0) fo.write(b, 0, n);
                    }
                    out = FileProvider.getUriForFile(MainActivity.this, "ir.fardatatile.app.files", f);
                } catch (Exception ignored) { }
                final Uri o = out;
                ui.post(() -> shareNow(body, o));
            });
        }
    }
}
