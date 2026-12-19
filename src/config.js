// Kolaa app settings. The help desk itself lives at EXEC_URL, so every change made there
// shows up in the app straight away. Nothing secret is kept here.
export const EXEC_URL = 'https://script.google.com/macros/s/AKfycbzzTMBj0NHyYK0D7O0Tt7D4R48o-hwZZp7SALa6LnHlGgC_3C7mIokk4kyGF6Ciih0r/exec';
export const FIREBASE = {
  apiKey: 'AIzaSyB6mSREo3dYkCnxJmBIFc0cBheRd1QRjSU',
  authDomain: 'kolaa-ca78e.firebaseapp.com',
  projectId: 'kolaa-ca78e',
  storageBucket: 'kolaa-ca78e.firebasestorage.app',
  messagingSenderId: '1093729974076',
  appId: '1:1093729974076:web:040e3bfa2f2bf727eb9039'
};
export const VAPID_KEY = 'BCZeY3hkcBX5UW_hKwc-bQa2_YCmPt-RVFrc-6F7tsgoZdMRhdbkbmF68qolE0sFx4B47Ckm3-JVO2LTBxLy4po';
export const APP_VERSION = '1.0.0';
export const APK_URL = typeof __APK_URL__ !== 'undefined' ? __APK_URL__ : '';
export const SITE_URL = typeof __SITE_URL__ !== 'undefined' ? __SITE_URL__ : '';   // the Kolaa web address (GitHub Pages)
