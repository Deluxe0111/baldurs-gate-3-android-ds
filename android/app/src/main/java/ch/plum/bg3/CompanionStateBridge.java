package ch.plum.bg3;

import android.content.Context;
import android.os.SystemClock;
import android.util.AtomicFile;
import android.util.Log;
import org.json.JSONObject;
import org.json.JSONArray;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.UUID;

/** Versioned read-only state channel. A per-window challenge rejects old snapshots. */
final class CompanionStateBridge {
    static final String TAG = "BG3DualScreen";
    final String session = UUID.randomUUID().toString();
    final File dir;
    private long sequence = -1;
    private long updated;
    private JSONObject current;

    CompanionStateBridge(Context host) {
        dir = new File(Launcher.userDir(host),
                "Larian Studios/Baldur's Gate 3/Script Extender/ThorCompanion");
    }

    static JSONObject read(File file, int limit) throws Exception {
        try (FileInputStream input = new FileInputStream(file);
             ByteArrayOutputStream bytes = new ByteArrayOutputStream()) {
            byte[] buffer = new byte[8192];
            int n;
            while ((n = input.read(buffer)) != -1) {
                if (bytes.size() + n > limit) throw new IOException("JSON size limit exceeded");
                bytes.write(buffer, 0, n);
            }
            return new JSONObject(new String(bytes.toByteArray(), StandardCharsets.UTF_8));
        }
    }

    void start() throws Exception {
        if (!dir.isDirectory() && !dir.mkdirs()) throw new IOException("Cannot create bridge directory");
        JSONObject request = new JSONObject();
        request.put("schema_version", 1);
        request.put("session", session);
        AtomicFile file = new AtomicFile(new File(dir, "request.json"));
        FileOutputStream stream = file.startWrite();
        try {
            stream.write(request.toString().getBytes(StandardCharsets.UTF_8));
            file.finishWrite(stream);
        } catch (Exception e) {
            file.failWrite(stream);
            throw e;
        }
        Log.i(TAG, "State request created: " + dir);
    }

    void stop() {
        File request = new File(dir, "request.json");
        try {
            if (session.equals(read(request, 4096).optString("session")))
                new AtomicFile(request).delete();
        } catch (Exception ignored) {}
    }

    JSONObject poll() {
        try {
            JSONObject next = read(new File(dir, "state.json"), 512 * 1024);
            long seq = next.optLong("sequence", -1);
            String source = next.optString("source");
            if (next.optInt("schema_version") == 1 && session.equals(next.optString("session"))
                    && ("fixture".equals(source) || "bg3se-host".equals(source))
                    && seq > sequence && next.optJSONObject("character") != null
                    && next.optJSONArray("spells") != null
                    && next.optJSONArray("spells").length() <= 1024) {
                sequence = seq;
                current = next;
                updated = SystemClock.elapsedRealtime();
            }
        } catch (Exception ignored) {
            // A writer may be mid-write, or no exporter may be installed.
        }
        if (current != null && SystemClock.elapsedRealtime() - updated <= 3500) return current;
        return null;
    }
}
