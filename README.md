# Kolaa — Kolaahalam staff app

Kolaa is the phone app for the **Kolaahalam Guest Help Desk** (Hotel Aradhana Inn · The Mainland Resorts, Yercaud & Kodaikanal).

* **Android 15+** — install `Kolaa.apk` from the Kolaa web page.
* **iPhone 13+ (iOS 17/18)** — open the Kolaa web page in Safari → Share → *Add to Home Screen*.

Staff sign in with the same User ID and PIN as the help desk. The app shows the live help desk full screen, so every change made to the help desk (Google Apps Script) appears in the app straight away — no app update needed. Phone alerts (Firebase Cloud Messaging) ring with Kolaa's own chime and show Kolaa's picture:

| Alert | Who | Sound |
|---|---|---|
| New / urgent / reopened / transferred request | HODs of that department (+ Management if urgent) | Kolaa chime |
| Level 1 escalation | HOD | Kolaa alert |
| Level 2 escalation | Operations Manager | Kolaa alert |
| Final escalation | GM / Management | Kolaa alert |
| Request closed | The staff member who logged it | Kolaa soft |

## How it is built
`src/` holds the app shell (`index.html`, `app.js`, service worker). `node build.mjs` writes `dist/`. GitHub Actions (`.github/workflows/kolaa.yml`) builds `Kolaa.apk` with Capacitor and publishes `dist/` + the APK on GitHub Pages on every push to `main`.

Release signing: add repository secrets `KOLAA_KEYSTORE_B64` (base64 of the keystore) and `KOLAA_KEYSTORE_PASSWORD`. Without them the build is debug-signed.
