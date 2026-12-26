"""Brands the Capacitor Android project for Kolaa (run after `npx cap add android` and build_art.py):
icons, splash, notification glyph + sounds, notification defaults, colours, signing and version from the build."""
import os, shutil, sys
import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
R = os.path.join(ROOT, 'android/app/src/main/res')
A = os.path.join(ROOT, 'art/out/android')
APP = os.path.join(ROOT, 'android/app')


def edit(path, old, new):
    s = open(path, encoding='utf-8').read()
    if new in s:
        return
    if old not in s:
        sys.exit(f'android_setup: could not find expected text in {path}: {old[:60]!r}')
    open(path, 'w', encoding='utf-8').write(s.replace(old, new, 1))


for d in ['mdpi', 'hdpi', 'xhdpi', 'xxhdpi', 'xxxhdpi']:
    for f in ['ic_launcher.png', 'ic_launcher_round.png', 'ic_launcher_foreground.png']:
        shutil.copy(f'{A}/mipmap-{d}/{f}', f'{R}/mipmap-{d}/{f}')
    os.makedirs(f'{R}/drawable-{d}', exist_ok=True)
    shutil.copy(f'{A}/drawable-{d}/ic_stat_kolaa.png', f'{R}/drawable-{d}/ic_stat_kolaa.png')
os.makedirs(f'{R}/raw', exist_ok=True)
for s in ['kolaa_chime', 'kolaa_alert', 'kolaa_soft']:
    shutil.copy(os.path.join(ROOT, f'art/out/sounds/{s}.wav'), f'{R}/raw/{s}.wav')

open(f'{R}/values/ic_launcher_background.xml', 'w').write(
    '<?xml version="1.0" encoding="utf-8"?>\n<resources>\n    <color name="ic_launcher_background">#F7F0DC</color>\n</resources>\n')
open(f'{R}/values/colors.xml', 'w').write('''<?xml version="1.0" encoding="utf-8"?>
<resources>
    <color name="colorPrimary">#1B2B42</color>
    <color name="colorPrimaryDark">#111D2E</color>
    <color name="colorAccent">#C9A25A</color>
    <color name="kolaa_navy">#1B2B42</color>
    <color name="kolaa_gold">#B8862F</color>
</resources>
''')

# splash pictures for Android 8-11 (Android 12+ uses the icon on navy)
hero = Image.open(os.path.join(ROOT, 'art/kolaa_full.png')).convert('RGBA')


def splash(w, h):
    y, x = np.mgrid[0:h, 0:w]
    d = np.sqrt(((x - w / 2) / w) ** 2 + ((y - h * .42) / h) ** 2)
    c0, c1 = np.array([42, 64, 101]), np.array([17, 29, 46])
    t = np.clip(d / .6, 0, 1)[..., None]
    im = Image.fromarray((c0 * (1 - t) + c1 * t).astype(np.uint8), 'RGB').convert('RGBA')
    kw = int(min(w, h) * .42)
    k = hero.resize((kw, int(kw * hero.height / hero.width)), Image.LANCZOS)
    im.alpha_composite(k, ((w - k.width) // 2, int(h * .42 - k.height / 2)))
    return im.convert('RGB')


for d, (w, h) in {'mdpi': (320, 480), 'hdpi': (480, 800), 'xhdpi': (720, 1280), 'xxhdpi': (960, 1600), 'xxxhdpi': (1280, 1920)}.items():
    for o, size in (('port', (w, h)), ('land', (h, w))):
        os.makedirs(f'{R}/drawable-{o}-{d}', exist_ok=True)
        splash(*size).save(f'{R}/drawable-{o}-{d}/splash.png')
splash(480, 800).save(f'{R}/drawable/splash.png')

edit(f'{R}/values/styles.xml', '''        <item name="android:background">@drawable/splash</item>
    </style>''', '''        <item name="android:background">@drawable/splash</item>
        <item name="windowSplashScreenBackground">@color/kolaa_navy</item>
        <item name="windowSplashScreenAnimatedIcon">@mipmap/ic_launcher_foreground</item>
        <item name="windowSplashScreenIconBackgroundColor">#F7F0DC</item>
        <item name="postSplashScreenTheme">@style/AppTheme.NoActionBar</item>
    </style>''')

# The window is plain navy, the colour of the splash. It must be a colour, not a picture: Capacitor copies the theme's
# window colour onto the screen when the app starts, and a picture there turned the strips behind the system bars
# black and made them flicker.
edit(f'{R}/values/styles.xml', '''        <item name="android:background">@null</item>
    </style>''', '''        <item name="android:background">@null</item>
        <item name="android:windowBackground">@color/kolaa_navy</item>
    </style>''')

# The page fills the whole screen, edge to edge, and paints the strips behind the status bar and the navigation bar
# itself, from the sizes MainActivity sends it. So the web view keeps one size (it only gets shorter while the
# keyboard is open) and every pixel on screen is drawn by the page: nothing at the top or bottom jumps or blinks.
MAIN_ACTIVITY = r'''package com.kolaahalam.kolaa;

import android.graphics.Color;
import android.os.Bundle;
import android.view.View;
import android.webkit.WebView;
import androidx.activity.EdgeToEdge;
import androidx.activity.SystemBarStyle;
import androidx.core.graphics.Insets;
import androidx.core.view.ViewCompat;
import androidx.core.view.WindowInsetsCompat;
import com.getcapacitor.BridgeActivity;
import com.getcapacitor.WebViewListener;
import java.util.Locale;

/**
 * Kolaa fills the whole screen, edge to edge. The page paints the strip behind the status bar (navy) and the strip
 * behind the navigation bar (navy on the splash, cream on the help desk) itself, using the sizes sent to it here as
 * --kolaa-sat, --kolaa-sar, --kolaa-sab and --kolaa-sal. The web view keeps one size the whole time (it only gets
 * shorter while the keyboard is open) and every pixel of the window is painted by the page, so nothing at the top
 * or the bottom of the screen jumps, flashes or blinks.
 */
public class MainActivity extends BridgeActivity {

    private static final int BARS = WindowInsetsCompat.Type.systemBars() | WindowInsetsCompat.Type.displayCutout();
    private static final int KEYBOARD = WindowInsetsCompat.Type.ime();
    private String safeArea = null;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        // Light status-bar icons and gesture line over the navy splash; the page turns the gesture line dark when the
        // cream help desk is showing. No grey scrim behind 3-button navigation: the page paints that strip itself.
        EdgeToEdge.enable(this, SystemBarStyle.dark(Color.TRANSPARENT), SystemBarStyle.dark(Color.TRANSPARENT));
        if (bridge == null || bridge.getWebView() == null) {
            return;
        }
        View frame = (View) bridge.getWebView().getParent();
        // Behind the keyboard: the help desk's cream, so nothing dark shows while the keyboard slides in or out.
        frame.setBackgroundColor(Color.rgb(250, 247, 230));
        ViewCompat.setOnApplyWindowInsetsListener(frame, (v, insets) -> {
            Insets bars = insets.getInsets(BARS);
            int keyboardHeight = insets.isVisible(KEYBOARD) ? insets.getInsets(KEYBOARD).bottom : 0;
            // The only size change the web view ever gets: it ends above the keyboard while someone types.
            if (v.getPaddingBottom() != keyboardHeight) {
                v.setPadding(0, 0, 0, keyboardHeight);
            }
            float density = getResources().getDisplayMetrics().density;
            String area = String.format(
                Locale.US,
                "%dpx %dpx %dpx %dpx",
                css(bars.top, density),
                css(bars.right, density),
                keyboardHeight > 0 ? 0 : css(bars.bottom, density),
                css(bars.left, density)
            );
            if (!area.equals(safeArea)) {
                safeArea = area;
                sendSafeArea();
            }
            // The page places itself with the --kolaa-* sizes, so the web view must not inset anything a second time.
            return new WindowInsetsCompat.Builder(insets)
                .setInsets(BARS, Insets.NONE)
                .setInsets(KEYBOARD, Insets.NONE)
                .setVisible(KEYBOARD, false)
                .build();
        });
        bridge.addWebViewListener(
            new WebViewListener() {
                @Override
                public void onPageCommitVisible(WebView view, String url) {
                    sendSafeArea();
                }

                @Override
                public void onPageLoaded(WebView view) {
                    sendSafeArea();
                }
            }
        );
    }

    /** Physical pixels to CSS pixels, rounded up like Chromium does for env(safe-area-inset-*). */
    private static int css(int px, float density) {
        return (int) Math.ceil(px / density);
    }

    private void sendSafeArea() {
        if (safeArea == null || bridge == null) {
            return;
        }
        String[] s = safeArea.split(" ");
        bridge.eval(
            "(function(r){r.setProperty('--kolaa-sat','" + s[0] + "');r.setProperty('--kolaa-sar','" + s[1] +
                "');r.setProperty('--kolaa-sab','" + s[2] + "');r.setProperty('--kolaa-sal','" + s[3] +
                "');})(document.documentElement.style);",
            null
        );
    }
}
'''
mains = [os.path.join(d, f) for d, _, fs in os.walk(f'{APP}/src/main/java') for f in fs if f == 'MainActivity.java']
if len(mains) != 1 or os.path.relpath(mains[0], f'{APP}/src/main/java') != os.path.join('com', 'kolaahalam', 'kolaa', 'MainActivity.java'):
    sys.exit(f'android_setup: expected one MainActivity.java in com/kolaahalam/kolaa, found {mains}')
open(mains[0], 'w', encoding='utf-8').write(MAIN_ACTIVITY)

man = f'{APP}/src/main/AndroidManifest.xml'
edit(man, 'android:allowBackup="true"', 'android:allowBackup="false"')
# keyboard: the page resizes itself above it (see MainActivity) instead of Android panning the whole screen
edit(man, '''            android:launchMode="singleTask"''', '''            android:launchMode="singleTask"
            android:windowSoftInputMode="adjustResize"''')
edit(man, '''        <provider''', '''        <!-- Kolaa notifications: status-bar glyph, accent colour and the default (requests) channel -->
        <meta-data android:name="com.google.firebase.messaging.default_notification_icon" android:resource="@drawable/ic_stat_kolaa" />
        <meta-data android:name="com.google.firebase.messaging.default_notification_color" android:resource="@color/kolaa_gold" />
        <meta-data android:name="com.google.firebase.messaging.default_notification_channel_id" android:value="kolaa_requests" />

        <provider''')
edit(man, '''    <uses-permission android:name="android.permission.INTERNET" />''', '''    <uses-permission android:name="android.permission.INTERNET" />
    <uses-permission android:name="android.permission.POST_NOTIFICATIONS" />
    <uses-permission android:name="android.permission.VIBRATE" />''')

g = f'{APP}/build.gradle'
edit(g, '''        versionCode 1
        versionName "1.0"''', '''        versionCode Integer.parseInt(System.getenv("KOLAA_VERSION_CODE") ?: "1")
        versionName System.getenv("KOLAA_VERSION_NAME") ?: "1.0"''')
edit(g, '''    buildTypes {
        release {''', '''    signingConfigs {
        release {
            // The release key lives only in the build service's secrets (KOLAA_KEYSTORE_*), never in the code.
            def ks = System.getenv("KOLAA_KEYSTORE_FILE")
            if (ks) {
                storeFile file(ks)
                storePassword System.getenv("KOLAA_KEYSTORE_PASSWORD")
                keyAlias System.getenv("KOLAA_KEY_ALIAS") ?: "kolaa"
                keyPassword System.getenv("KOLAA_KEY_PASSWORD") ?: System.getenv("KOLAA_KEYSTORE_PASSWORD")
            }
        }
    }
    buildTypes {
        release {
            if (System.getenv("KOLAA_KEYSTORE_FILE")) signingConfig signingConfigs.release''')

shutil.copy(os.path.join(ROOT, 'art/google-services.json'), f'{APP}/google-services.json')
print('android branded for Kolaa')
