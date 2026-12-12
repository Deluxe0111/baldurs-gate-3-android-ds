package ch.plum.bg3;

import android.content.Context;
import android.graphics.Color;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.graphics.Typeface;
import android.view.Gravity;
import android.widget.Button;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import java.io.File;

/** Local preview only. No action here is sent to BG3. */
final class DualScreenPanel extends LinearLayout {
    private static final String[][] ACTIONS = {
        {"attack", "Attack"}, {"fire_bolt", "Fire Bolt"}, {"ray_of_frost", "Ray of Frost"},
        {"magic_missile", "Magic Missile"}, {"shield", "Shield"}, {"healing_word", "Healing Word"},
        {"dash", "Dash"}, {"disengage", "Disengage"}, {"hide", "Hide"},
        {"jump", "Jump"}, {"help", "Help"}, {"end_turn", "End Turn"}
    };
    private final TextView status;
    private final LinearLayout body;
    private final File icons;

    DualScreenPanel(Context context, Context storage) {
        super(context);
        File root = storage.getExternalFilesDir(null);
        icons = root == null ? null : new File(root, "dualscreen/icons");
        setOrientation(VERTICAL);
        setPadding(dp(8), dp(6), dp(8), dp(6));
        setBackgroundColor(0xff181510);
        TextView title = text("BG3  /  COMPANION PREVIEW", 16);
        title.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        addView(title);
        LinearLayout tabs = new LinearLayout(context);
        addView(tabs);
        for (String name : new String[]{"Actions", "Inventory", "Spells", "Party", "Map"}) {
            Button b = new Button(context);
            b.setAllCaps(false);
            b.setText(name);
            b.setTextSize(11);
            b.setPadding(0, 0, 0, 0);
            tabs.addView(b, new LayoutParams(0, dp(40), 1));
            b.setOnClickListener(v -> showTab(name));
        }
        ScrollView scroll = new ScrollView(context);
        addView(scroll, new LayoutParams(-1, 0, 1));
        body = new LinearLayout(context);
        body.setOrientation(VERTICAL);
        scroll.addView(body);
        status = text("Mock data — nothing is sent to the game.", 12);
        addView(status);
        showTab("Actions");
    }

    private int dp(int n) {
        return Math.round(n * getResources().getDisplayMetrics().density);
    }

    private TextView text(String s, int size) {
        TextView t = new TextView(getContext());
        t.setText(s);
        t.setTextSize(size);
        t.setTextColor(0xffead0a0);
        return t;
    }

    private void showTab(String name) {
        body.removeAllViews();
        status.setText("Mock data — " + name);
        if (!name.equals("Actions") && !name.equals("Spells")) {
            body.addView(text(name + " — not connected to game state yet.", 15));
            return;
        }
        LinearLayout row = null;
        int col = 0;
        for (String[] item : ACTIONS) {
            if (name.equals("Spells") && !(item[0].equals("fire_bolt") || item[0].equals("ray_of_frost")
                    || item[0].equals("magic_missile") || item[0].equals("shield")
                    || item[0].equals("healing_word"))) continue;
            if (col++ % 6 == 0) {
                row = new LinearLayout(getContext());
                body.addView(row, new LayoutParams(-1, -2));
            }
            LinearLayout slot = new LinearLayout(getContext());
            slot.setOrientation(VERTICAL);
            slot.setGravity(Gravity.CENTER);
            slot.setPadding(dp(2), dp(3), dp(2), dp(3));
            slot.setBackgroundColor(0xff352b20);
            LayoutParams lp = new LayoutParams(0, dp(75), 1);
            lp.setMargins(dp(2), dp(2), dp(2), dp(2));
            row.addView(slot, lp);
            Bitmap bitmap = loadIcon(item[0]);
            if (bitmap != null) {
                ImageView image = new ImageView(getContext());
                image.setImageBitmap(bitmap);
                image.setScaleType(ImageView.ScaleType.FIT_CENTER);
                slot.addView(image, new LayoutParams(dp(34), dp(34)));
            }
            TextView label = text(item[1], 10);
            label.setGravity(Gravity.CENTER);
            slot.addView(label);
            slot.setContentDescription(item[1] + ", mock action");
            slot.setFocusable(true);
            slot.setOnClickListener(v -> {
                status.setText("Mock selected: " + item[1] + " (no game command)");
                android.util.Log.i("BG3DualScreen", "Mock selected: " + item[0]);
            });
        }
        if (row != null) while (col++ % 6 != 0) row.addView(new android.view.View(getContext()), new LayoutParams(0, 1, 1));
    }

    private Bitmap loadIcon(String key) {
        if (icons == null) return null;
        File f = new File(icons, key + ".png");
        if (!f.isFile() || f.length() > 2_000_000) return null;
        BitmapFactory.Options o = new BitmapFactory.Options();
        o.inJustDecodeBounds = true;
        BitmapFactory.decodeFile(f.getPath(), o);
        if (o.outWidth <= 0 || o.outHeight <= 0 || o.outWidth > 256 || o.outHeight > 256) return null;
        return BitmapFactory.decodeFile(f.getPath());
    }
}
