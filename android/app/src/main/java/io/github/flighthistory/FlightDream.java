package io.github.flighthistory;

import android.graphics.Color;
import android.os.Handler;
import android.os.Looper;
import android.service.dreams.DreamService;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;

/** Google TV / Android TV screensaver that shows the page served by server.py. */
public class FlightDream extends DreamService {
    private static final long RETRY_MS = 15_000;
    private static final int GROUND = Color.parseColor("#1E2326");
    private final Handler handler = new Handler(Looper.getMainLooper());
    private WebView web;

    @Override
    public void onAttachedToWindow() {
        super.onAttachedToWindow();
        setInteractive(false);   // any remote press ends the screensaver, like the stock one
        setFullscreen(true);
        setScreenBright(true);

        web = new WebView(this);
        web.setBackgroundColor(GROUND);
        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setCacheMode(WebSettings.LOAD_NO_CACHE);
        web.setWebViewClient(new WebViewClient() {
            @Override
            public void onReceivedError(WebView view, WebResourceRequest req, WebResourceError err) {
                // server asleep or rebooting: keep a dark screen and try again shortly
                if (req.isForMainFrame()) {
                    view.loadData("<body style='margin:0;background:%231E2326'></body>", "text/html", null);
                    handler.postDelayed(FlightDream.this::load, RETRY_MS);
                }
            }
        });
        setContentView(web);
        load();
    }

    private void load() {
        if (web != null) web.loadUrl(BuildConfig.PAGE_URL);
    }

    @Override
    public void onDetachedFromWindow() {
        handler.removeCallbacksAndMessages(null);
        if (web != null) {
            web.stopLoading();
            web.destroy();
            web = null;
        }
        super.onDetachedFromWindow();
    }
}
