package net.terrieradder.game2048;

import android.os.Bundle;
import android.webkit.WebView;
import android.widget.Toast;
import androidx.activity.OnBackPressedCallback;
import com.getcapacitor.BridgeActivity;

public class MainActivity extends BridgeActivity {
    private long lastBackExitMs = 0L;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);

        getOnBackPressedDispatcher().addCallback(this, new OnBackPressedCallback(true) {
            @Override
            public void handleOnBackPressed() {
                WebView webView = getBridge() != null ? getBridge().getWebView() : null;
                if (webView == null) {
                    finish();
                    return;
                }
                webView.evaluateJavascript(
                    "(function(){ try { return typeof window.__handleAndroidBack === 'function' ? window.__handleAndroidBack() : 'exit'; } catch(e) { return 'exit'; } })()",
                    result -> {
                        if (result != null && result.contains("handled")) {
                            return;
                        }
                        long now = System.currentTimeMillis();
                        if (now - lastBackExitMs < 2000L) {
                            finish();
                        } else {
                            lastBackExitMs = now;
                            Toast.makeText(MainActivity.this, "Press back again to exit / 再按一次退出 2048 Arena", Toast.LENGTH_SHORT).show();
                        }
                    }
                );
            }
        });
    }
}
