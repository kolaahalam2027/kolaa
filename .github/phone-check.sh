#!/bin/bash
# Kolaa phone check (runs inside the Android emulator job of .github/workflows/kolaa-check.yml).
# Opens the live Kolaa app (old.apk, from the Kolaa web page) and the app built from this branch (new.apk)
# one after the other and records the screen: opening the app, the keyboard on the sign-in page (User ID box,
# then the PIN box) and coming back to the app from the home screen.
set -u
OUT=out
PKG=com.kolaahalam.kolaa
mkdir -p "$OUT"

# Like the staff phones: gesture navigation and a punch-hole camera
adb shell cmd overlay enable com.android.internal.systemui.navbar.gestural >/dev/null 2>&1
adb shell cmd overlay enable com.android.internal.display.cutout.emulation.hole >/dev/null 2>&1
adb shell settings put secure show_ime_with_hard_keyboard 1 >/dev/null 2>&1
sleep 8
{
  echo "android $(adb shell getprop ro.build.version.release | tr -d '\r') (API $(adb shell getprop ro.build.version.sdk | tr -d '\r'))"
  adb shell wm size | tr -d '\r'
  adb shell wm density | tr -d '\r'
  echo "webview: $(adb shell dumpsys webviewupdate | grep -m1 -i 'Current WebView package' | tr -d '\r')"
  adb shell cmd overlay list | grep -i -E 'navbar|cutout' | tr -d '\r'
} > "$OUT/device.txt" 2>&1
cat "$OUT/device.txt"

shot() { adb exec-out screencap -p > "$OUT/$1.png"; }

for v in old new; do
  [ -f "$v.apk" ] || { echo "no $v.apk"; continue; }
  echo "=== $v"
  adb uninstall "$PKG" >/dev/null 2>&1
  adb install -r -g "$v.apk" || { echo "install of $v.apk failed"; continue; }
  adb shell input keyevent KEYCODE_HOME
  sleep 4

  # 1) opening the app: 40 seconds of screen recording (splash -> help desk sign-in)
  adb shell screenrecord --bit-rate 8000000 --time-limit 40 "/sdcard/$v.mp4" &
  rec=$!
  sleep 2
  adb shell am start -W -n "$PKG/.MainActivity" | tr -d '\r'
  for t in 2 5 9 14 20 28; do
    sleep $(( t - ${last:-0} )); last=$t
    shot "${v}_t$(printf %02d $t)"
  done
  unset last
  wait $rec
  adb pull "/sdcard/$v.mp4" "$OUT/$v.mp4" >/dev/null
  adb shell dumpsys window windows | grep -A60 -E "Window #[0-9]+ Window\{[^}]*$PKG" | head -90 | tr -d '\r' > "$OUT/${v}_window.txt"
  adb shell dumpsys SurfaceFlinger | grep -B2 -A12 "$PKG" | head -120 | tr -d '\r' > "$OUT/${v}_layers.txt"

  # 2) keyboard on the sign-in page: tap the User ID box, type, Tab to the PIN box, close the keyboard (16 s)
  adb shell uiautomator dump /sdcard/ui.xml 2>&1 | tail -1
  adb pull /sdcard/ui.xml "$OUT/${v}_ui.xml" >/dev/null 2>&1
  xy=$(python3 - "$OUT/${v}_ui.xml" <<'PY'
import re, sys
try:
    s = open(sys.argv[1], encoding='utf-8').read()
except OSError:
    sys.exit()
for m in re.finditer(r'<node [^>]*class="android\.widget\.EditText"[^>]*>', s):
    b = re.search(r'bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', m.group(0))
    if b:
        x1, y1, x2, y2 = map(int, b.groups())
        print((x1 + x2) // 2, (y1 + y2) // 2)
        break
PY
)
  # where the User ID box sits on this 1080x2400 screen in both apps (run 1 screenshots), if the dump finds nothing
  xy=${xy:-540 1668}
  echo "text box at: $xy"
  adb shell screenrecord --bit-rate 8000000 --time-limit 16 "/sdcard/${v}_kb.mp4" &
  rec=$!
  sleep 1
  adb shell input tap $xy
  sleep 3; shot "${v}_kb_open"
  adb shell input text kolaa
  sleep 2; shot "${v}_kb_typed"
  adb shell input keyevent KEYCODE_TAB
  sleep 3; shot "${v}_kb_pin"
  adb shell input keyevent KEYCODE_BACK
  sleep 3; shot "${v}_kb_closed"
  wait $rec
  adb pull "/sdcard/${v}_kb.mp4" "$OUT/${v}_kb.mp4" >/dev/null

  # 3) back to the app from the home screen (10 s)
  adb shell input keyevent KEYCODE_HOME
  sleep 3
  adb shell screenrecord --bit-rate 8000000 --time-limit 10 "/sdcard/${v}_resume.mp4" &
  rec=$!
  sleep 1
  adb shell am start -n "$PKG/.MainActivity" | tr -d '\r'
  sleep 6; shot "${v}_resume"
  wait $rec
  adb pull "/sdcard/${v}_resume.mp4" "$OUT/${v}_resume.mp4" >/dev/null
  adb shell am force-stop "$PKG"
done
ls -la "$OUT"
