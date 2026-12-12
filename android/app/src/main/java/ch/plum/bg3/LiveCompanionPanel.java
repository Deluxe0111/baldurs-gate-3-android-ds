package ch.plum.bg3;

import android.content.Context;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.os.Handler;
import android.os.Looper;
import android.util.Log;
import android.view.Gravity;
import android.widget.Button;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import org.json.JSONArray;
import org.json.JSONObject;
import java.io.File;
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;

/** Real-data viewer. Never casts spells or mutates game state. */
final class LiveCompanionPanel extends LinearLayout {
    private final Context host;
    private final TextView header, status, details;
    private final LinearLayout body;
    private final ScrollView scroll;
    private final Handler ui = new Handler(Looper.getMainLooper());
    private ScheduledExecutorService worker;
    private CompanionStateBridge bridge;
    private JSONObject catalogue = new JSONObject();
    private JSONObject current;
    private String tab = "Spells", fingerprint = "";
    private final File assets;
    private static final int GOLD = 0xffead0a0;

    LiveCompanionPanel(Context context, Context host) {
        super(context);
        this.host = host;
        File ext = host.getExternalFilesDir(null);
        assets = new File(ext == null ? host.getFilesDir() : ext, "dualscreen");
        setOrientation(VERTICAL);
        setBackgroundColor(0xff181510);
        setPadding(dp(8), dp(5), dp(8), dp(5));
        header = text("Waiting for game-state exporter", 15);
        addView(header);
        LinearLayout tabs = new LinearLayout(context);
        addView(tabs);
        for (String name : new String[]{"Spells", "Resources", "Inventory"}) {
            Button b = new Button(context);
            b.setAllCaps(false);
            b.setText(name);
            b.setTextSize(12);
            tabs.addView(b, new LayoutParams(0, dp(40), 1));
            b.setOnClickListener(v -> { tab = name; fingerprint = ""; render(current); });
        }
        scroll = new ScrollView(context);
        addView(scroll, new LayoutParams(-1, 0, 1));
        body = new LinearLayout(context);
        body.setOrientation(VERTICAL);
        scroll.addView(body);
        details = text("", 12);
        details.setMaxLines(3);
        addView(details);
        status = text("Read-only bridge; no gameplay commands", 11);
        addView(status);
    }

    private int dp(int n) { return Math.round(n * getResources().getDisplayMetrics().density); }
    private TextView text(String s, int size) {
        TextView t = new TextView(getContext());
        t.setText(s); t.setTextColor(GOLD); t.setTextSize(size);
        return t;
    }

    @Override protected void onAttachedToWindow() {
        super.onAttachedToWindow();
        if (worker != null) return;
        final CompanionStateBridge connection = new CompanionStateBridge(host);
        bridge = connection;
        worker = Executors.newSingleThreadScheduledExecutor();
        worker.execute(() -> {
            try { connection.start(); }
            catch (Exception e) {
                Log.w(CompanionStateBridge.TAG, "Cannot start bridge", e);
                ui.post(() -> { if (bridge == connection) status.setText("Cannot start state bridge"); });
                return;
            }
            JSONObject loaded = new JSONObject();
            try {
                JSONObject root = CompanionStateBridge.read(new File(assets, "catalogue.json"), 32 * 1024 * 1024);
                if (root.optInt("schema_version") == 1 && root.optJSONObject("spells") != null)
                    loaded = root.optJSONObject("spells");
            } catch (Exception e) { Log.i(CompanionStateBridge.TAG, "No usable local catalogue"); }
            final JSONObject data = loaded;
            ui.post(() -> { if (bridge == connection) { catalogue = data; fingerprint = ""; } });
        });
        worker.scheduleWithFixedDelay(() -> {
            JSONObject snapshot = connection.poll();
            ui.post(() -> { if (bridge == connection) render(snapshot); });
        }, 500, 1000, TimeUnit.MILLISECONDS);
    }

    @Override protected void onDetachedFromWindow() {
        CompanionStateBridge old = bridge;
        bridge = null;
        if (worker != null) {
            worker.shutdownNow();
            worker = null;
        }
        // The old worker may still be finishing a read. Its callbacks are ignored.
        if (old != null) old.stop();
        super.onDetachedFromWindow();
    }

    private void render(JSONObject snapshot) {
        current = snapshot;
        if (snapshot == null) {
            header.setText("Waiting for game-state exporter");
            status.setText("No fresh state. BG3LE Android adapter is not installed.");
            if (!"offline".equals(fingerprint)) {
                fingerprint = "offline"; body.removeAllViews(); details.setText("");
                body.addView(text("Start the fixture sender to test the bridge, or a compatible exporter.", 14));
            }
            return;
        }
        JSONObject character = snapshot.optJSONObject("character");
        boolean fixture = "fixture".equals(snapshot.optString("source"));
        header.setText((fixture ? "FIXTURE / " : "HOST CHARACTER / ")
                + character.optString("name", "Unknown") + "   HP "
                + number(character, "hp") + " / " + number(character, "max_hp"));
        status.setText(fixture ? "Synthetic state — read only" : "Exporter connected — read only; not active-character tracking");
        String field = tab.equals("Resources") ? "resources" : tab.equals("Inventory") ? "inventory" : "spells";
        JSONArray entries = snapshot.optJSONArray(field);
        String next = field + "|" + character.optString("id") + "|" + String.valueOf(entries);
        if (next.equals(fingerprint)) return;
        fingerprint = next;
        body.removeAllViews(); details.setText("");
        if (entries == null || entries.length() == 0) {
            body.addView(text(field + " — no entries reported (may be unavailable).", 14));
            return;
        }
        if (!field.equals("spells")) {
            for (int i = 0; i < Math.min(entries.length(), 512); i++) {
                JSONObject row = entries.optJSONObject(i);
                if (row == null) continue;
                TextView label = text(row.optString("name", row.optString("id", "Unknown"))
                        + (field.equals("resources") ? "   L" + number(row, "level") + "   " + number(row, "amount") + " / " + number(row, "max")
                        : ""), 13);
                label.setPadding(dp(4), dp(4), dp(4), dp(4)); body.addView(label);
            }
            return;
        }
        LinearLayout row = null;
        int col = 0;
        for (int i = 0; i < entries.length(); i++) {
            JSONObject spell = entries.optJSONObject(i);
            if (spell == null) continue;
            String id = spell.optString("id");
            if (id.isEmpty()) continue;
            JSONObject entry = catalogue.optJSONObject(id);
            if (entry == null) entry = new JSONObject();
            String name = nonempty(entry, "display_name", nonempty(spell, "name", id));
            String description = nonempty(entry, "description", id);
            if (col++ % 6 == 0) {
                row = new LinearLayout(getContext());
                body.addView(row, new LayoutParams(-1, -2));
            }
            LinearLayout slot = new LinearLayout(getContext());
            slot.setOrientation(VERTICAL); slot.setGravity(Gravity.CENTER);
            slot.setBackgroundColor(0xff352b20);
            LayoutParams lp = new LayoutParams(0, dp(76), 1);
            lp.setMargins(dp(2), dp(2), dp(2), dp(2)); row.addView(slot, lp);
            Bitmap image = icon(entry.optString("image"));
            if (image != null) {
                ImageView view = new ImageView(getContext());
                view.setImageBitmap(image);
                slot.addView(view, new LayoutParams(dp(32), dp(32)));
            }
            TextView label = text(name, 10);
            label.setMaxLines(2); label.setGravity(Gravity.CENTER); slot.addView(label);
            slot.setContentDescription(name + ", inspect only");
            slot.setOnClickListener(v -> details.setText(name + ": " + description));
        }
        if (row != null) while (col++ % 6 != 0)
            row.addView(new android.view.View(getContext()), new LayoutParams(0, 1, 1));
    }

    private static String nonempty(JSONObject object, String key, String fallback) {
        String s = object.isNull(key) ? "" : object.optString(key, "");
        return s.isEmpty() ? fallback : s;
    }
    private static String number(JSONObject o, String key) {
        Object n = o.opt(key);
        return n instanceof Number ? n.toString() : "?";
    }
    private Bitmap icon(String filename) {
        if (!filename.matches("asset_[a-f0-9]{24}\\.png")) return null;
        File file = new File(new File(assets, "icons"), filename);
        if (!file.isFile() || file.length() > 2_000_000) return null;
        BitmapFactory.Options opt = new BitmapFactory.Options(); opt.inJustDecodeBounds = true;
        BitmapFactory.decodeFile(file.getPath(), opt);
        if (opt.outWidth <= 0 || opt.outHeight <= 0 || opt.outWidth > 256 || opt.outHeight > 256) return null;
        return BitmapFactory.decodeFile(file.getPath());
    }
}
