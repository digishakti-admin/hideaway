'use strict';

// ── Service Worker & PWA ─────────────────────────────────
async function registerSW() {
  if (!('serviceWorker' in navigator)) return null;

  try {
    const reg = await navigator.serviceWorker.register('/sw.js', { scope: '/' });
    console.log('SW registered');
    return reg;
  } catch (e) {
    console.warn('SW registration failed:', e);
    return null;
  }
}

function isStandalonePWA() {
  return window.matchMedia('(display-mode: standalone)').matches;
}


// ── Push Subscription ────────────────────────────────────
function urlBase64ToUint8Array(base64String) {
  const padding = '='.repeat((4 - base64String.length % 4) % 4);
  const base64 = (base64String + padding)
    .replace(/-/g, '+')
    .replace(/_/g, '/');

  const rawData = window.atob(base64);

  return Uint8Array.from(
    [...rawData].map(c => c.charCodeAt(0))
  );
}

async function sendSubscriptionToServer(subscription) {
  const sub = subscription.toJSON();

  const res = await fetch('/subscribe', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      endpoint: sub.endpoint,
      keys: sub.keys
    })
  });

  if (!res.ok) {
    throw new Error(`Subscription save failed: ${res.status}`);
  }
}

async function subscribeToPush() {
  try {
    if (!('serviceWorker' in navigator) || !('PushManager' in window)) {
      console.warn('Push notifications are not supported');
      return false;
    }

    const reg = await navigator.serviceWorker.ready;

    // Already subscribed: make sure the server knows about it.
    let subscription = await reg.pushManager.getSubscription();

    if (subscription) {
      await sendSubscriptionToServer(subscription);
      return true;
    }

    const keyRes = await fetch('/push/vapid-public-key');

    if (!keyRes.ok) {
      throw new Error(`Unable to obtain VAPID key: ${keyRes.status}`);
    }

    const { publicKey } = await keyRes.json();

    if (!publicKey) {
      throw new Error('VAPID public key missing');
    }

    subscription = await reg.pushManager.subscribe({
      userVisibleOnly: true,
      applicationServerKey: urlBase64ToUint8Array(publicKey)
    });

    await sendSubscriptionToServer(subscription);

    return true;

  } catch (e) {
    console.warn('Push subscription failed:', e);
    return false;
  }
}

async function hasPushSubscription() {
  try {
    if (!('serviceWorker' in navigator) || !('PushManager' in window)) {
      return false;
    }

    const reg = await navigator.serviceWorker.ready;
    const subscription = await reg.pushManager.getSubscription();

    return !!subscription;
  } catch (e) {
    console.warn('Unable to check push subscription:', e);
    return false;
  }
}

function setNotificationButtonActive(button) {
  button.textContent = 'Notifications active';
  button.disabled = true;
  button.style.opacity = '0.5';
}

function setNotificationButtonReady(button) {
  button.textContent = 'Allow notifications';
  button.disabled = false;
  button.style.opacity = '';
}


// ── Install Prompt ───────────────────────────────────────
let deferredPrompt = null;

window.addEventListener('beforeinstallprompt', e => {
  e.preventDefault();
  deferredPrompt = e;

  if (isStandalonePWA()) return;

  const banner = document.getElementById('install-banner');

  if (banner) {
    banner.classList.remove('hidden');
  }
});

window.addEventListener('appinstalled', () => {
  deferredPrompt = null;

  const banner = document.getElementById('install-banner');

  if (banner) {
    banner.classList.add('hidden');
  }

  console.log('The Hideaway installed');
});

async function installPWA() {
  if (!deferredPrompt) return;

  deferredPrompt.prompt();

  try {
    const choice = await deferredPrompt.userChoice;

    if (choice.outcome === 'accepted') {
      const banner = document.getElementById('install-banner');

      if (banner) {
        banner.classList.add('hidden');
      }
    }
  } finally {
    deferredPrompt = null;
  }
}


// ── Countdown ────────────────────────────────────────────
function initCountdown(targetDateStr) {
  if (!targetDateStr) return;

  const target = new Date(targetDateStr).getTime();

  function update() {
    const now = Date.now();
    const diff = target - now;

    if (diff <= 0) {
      document.getElementById('cd-days').textContent = '00';
      document.getElementById('cd-hours').textContent = '00';
      document.getElementById('cd-minutes').textContent = '00';
      document.getElementById('cd-seconds').textContent = '00';
      return;
    }

    const days = Math.floor(diff / 86400000);
    const hours = Math.floor((diff % 86400000) / 3600000);
    const minutes = Math.floor((diff % 3600000) / 60000);
    const seconds = Math.floor((diff % 60000) / 1000);

    const pad = n => String(n).padStart(2, '0');

    document.getElementById('cd-days').textContent = pad(days);
    document.getElementById('cd-hours').textContent = pad(hours);
    document.getElementById('cd-minutes').textContent = pad(minutes);
    document.getElementById('cd-seconds').textContent = pad(seconds);
  }

  update();
  setInterval(update, 1000);
}


// ── Init ─────────────────────────────────────────────────
document.addEventListener('DOMContentLoaded', async () => {
  await registerSW();

  // Hide install banner when already running as installed PWA.
  const installBanner = document.getElementById('install-banner');

  if (installBanner && isStandalonePWA()) {
    installBanner.classList.add('hidden');
  }

  // Notification button.
  const pushTrigger = document.getElementById('enable-notifications');

  if (pushTrigger) {
    if (!('Notification' in window) || !('PushManager' in window)) {
      pushTrigger.style.display = 'none';

    } else {
      if (Notification.permission === 'granted') {
        // Permission is already granted. Show the correct UI immediately,
        // then refresh the actual push subscription in the background.
        setNotificationButtonActive(pushTrigger);
        subscribeToPush().catch(e =>
          console.warn('Push subscription refresh failed:', e)
        );

      } else if (Notification.permission === 'denied') {
        pushTrigger.textContent = 'Notifications blocked';
        pushTrigger.disabled = true;
        pushTrigger.style.opacity = '0.5';

      } else {
        setNotificationButtonReady(pushTrigger);

        pushTrigger.addEventListener('click', async () => {
          pushTrigger.disabled = true;

          try {
            const permission = await Notification.requestPermission();

            if (permission === 'granted') {
              const success = await subscribeToPush();

              if (success) {
                setNotificationButtonActive(pushTrigger);
              } else {
                setNotificationButtonReady(pushTrigger);
              }

            } else if (permission === 'denied') {
              pushTrigger.textContent = 'Notifications blocked';
              pushTrigger.disabled = true;
              pushTrigger.style.opacity = '0.5';

            } else {
              setNotificationButtonReady(pushTrigger);
            }

          } catch (e) {
            console.warn('Notification setup failed:', e);
            setNotificationButtonReady(pushTrigger);
          }
        });
      }
    }
  }

  // Countdown.
  const cdEl = document.getElementById('countdown');

  if (cdEl) {
    initCountdown(cdEl.dataset.target);
  }

  // Install button.
  const installBtn = document.getElementById('install-btn');

  if (installBtn) {
    installBtn.addEventListener('click', installPWA);
  }
});
