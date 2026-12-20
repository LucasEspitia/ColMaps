package com.colmaps.app;

import android.Manifest;
import android.content.pm.ApplicationInfo;
import android.content.pm.PackageManager;
import android.os.Build;
import android.os.Bundle;
import androidx.activity.result.contract.ActivityResultContracts;
import android.webkit.WebView;
import androidx.activity.OnBackPressedCallback;
import androidx.activity.EdgeToEdge;
import com.getcapacitor.BridgeActivity;

public class MainActivity extends BridgeActivity {

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        EdgeToEdge.enable(this);

        // Android 17 enforces local network access for WebView requests to the host.
        if (Build.VERSION.SDK_INT >= 37
                && (getApplicationInfo().flags & ApplicationInfo.FLAG_DEBUGGABLE) != 0
                && getBridge().getLocalUrl().startsWith("http://localhost")
                && checkSelfPermission(Manifest.permission.ACCESS_LOCAL_NETWORK)
                    != PackageManager.PERMISSION_GRANTED) {
            var network = registerForActivityResult(new ActivityResultContracts.RequestPermission(), granted -> {
                // The first POI request may have raced the permission dialog.
                if (granted) getBridge().getWebView().reload();
            });
            if (savedInstanceState == null) network.launch(Manifest.permission.ACCESS_LOCAL_NETWORK);
        }

        // Let Angular handle existing history entries before leaving the activity.
        getOnBackPressedDispatcher().addCallback(this, new OnBackPressedCallback(true) {
            @Override
            public void handleOnBackPressed() {
                WebView webView = getBridge().getWebView();
                webView.evaluateJavascript(
                    "window.dispatchEvent(new Event('colmapsback', {cancelable:true}))",
                    result -> {
                        if (!"false".equals(result)) navigateBack(webView);
                    });
            }

            private void navigateBack(WebView webView) {
                if (webView.canGoBack()) {
                    webView.goBack();
                    return;
                }

                setEnabled(false);
                try {
                    getOnBackPressedDispatcher().onBackPressed();
                } finally {
                    setEnabled(true);
                }
            }
        });
    }
}
