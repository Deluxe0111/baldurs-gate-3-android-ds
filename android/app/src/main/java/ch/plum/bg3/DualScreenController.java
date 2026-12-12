package ch.plum.bg3;

import android.app.Activity;
import android.app.Presentation;
import android.hardware.display.DisplayManager;
import android.os.Handler;
import android.os.Looper;
import android.util.Log;
import android.view.Display;
import android.view.WindowManager;

/** Owns only the companion window; never changes the native game surface. */
final class DualScreenController implements DisplayManager.DisplayListener {
    private static final String TAG = "BG3DualScreen";
    private final Activity host;
    private final boolean bridgeMode;
    private final DisplayManager displays;
    private Presentation panel;
    private boolean running;
    private String status = "Preview not started";

    DualScreenController(Activity host) {
        this(host, false);
    }

    DualScreenController(Activity host, boolean bridgeMode) {
        this.host = host;
        this.bridgeMode = bridgeMode;
        displays = host.getSystemService(DisplayManager.class);
    }

    String status() { return status; }

    void start() {
        if (running || displays == null) return;
        running = true;
        displays.registerDisplayListener(this, new Handler(Looper.getMainLooper()));
        reconcile();
    }

    void stop() {
        if (running) displays.unregisterDisplayListener(this);
        running = false;
        closePanel();
    }

    private void closePanel() {
        Presentation old = panel;
        panel = null;
        if (old != null) old.dismiss();
    }

    private void report(String message) {
        status = message;
        Log.i(TAG, message);
    }

    private void reconcile() {
        if (!running || host.isFinishing() || host.isDestroyed()) return;
        Display main = host.getWindowManager().getDefaultDisplay();
        Display candidate = null;
        int count = 0;
        for (Display d : displays.getDisplays()) {
            Log.i(TAG, "Display " + d.getDisplayId() + " " + d.getName()
                    + " flags=" + d.getFlags() + " state=" + d.getState());
        }
        for (Display d : displays.getDisplays(DisplayManager.DISPLAY_CATEGORY_PRESENTATION)) {
            if (d.getDisplayId() == main.getDisplayId() || !d.isValid()
                    || d.getState() == Display.STATE_OFF) continue;
            candidate = d;
            count++;
        }
        if (count != 1) {
            closePanel();
            report(count == 0 ? "No active secondary presentation display found."
                    : "Multiple secondary displays found; disconnect external displays for preview.");
            return;
        }
        if (panel != null && panel.isShowing()
                && panel.getDisplay().getDisplayId() == candidate.getDisplayId()) return;
        closePanel();
        try {
            Presentation next = new Presentation(host, candidate);
            next.setContentView(bridgeMode
                    ? new LiveCompanionPanel(next.getContext(), host)
                    : new DualScreenPanel(next.getContext(), host));
            // Touch remains enabled; don't deliberately take keyboard/gamepad focus.
            next.getWindow().addFlags(WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE
                    | WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
            next.getWindow().getDecorView().setSystemUiVisibility(
                    android.view.View.SYSTEM_UI_FLAG_FULLSCREEN
                    | android.view.View.SYSTEM_UI_FLAG_HIDE_NAVIGATION
                    | android.view.View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY);
            next.setOnDismissListener(dialog -> { if (panel == next) panel = null; });
            next.show();
            panel = next;
            report((bridgeMode ? "Bridge companion" : "Mock companion") + " active on display " + candidate.getDisplayId());
        } catch (RuntimeException e) {
            report("Secondary display unavailable: " + e.getMessage());
            Log.w(TAG, "Presentation failed", e);
        }
    }

    @Override public void onDisplayAdded(int id) { reconcile(); }
    @Override public void onDisplayRemoved(int id) { reconcile(); }
    @Override public void onDisplayChanged(int id) { reconcile(); }
}
