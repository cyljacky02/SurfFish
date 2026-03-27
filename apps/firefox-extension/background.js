const api = globalThis.browser ?? globalThis.chrome;
const { DEFAULT_UI_LANGUAGE, normalizeUiLanguage } = globalThis.SurfFishI18n;

const DEFAULT_SETTINGS = {
  apiBaseUrl: "https://d2d3219659da2l.cloudfront.net",
  apiKey: "scan-platform-mvp-key-20260326",
  scanTimeout: 15,
  autoScan: true,
  showBanner: true,
  blockHighRiskInterstitial: false,
  insecureFetch: false,
  badgeOnLowRisk: true,
  protectionEnabled: false,
  uiLanguage: DEFAULT_UI_LANGUAGE,
  whitelistRules: []
};

const RECENT_SCAN_TTL_MS = 5 * 60 * 1000;
const MAX_FEEDBACK_EVENTS = 200;
const MAX_USER_SITE_DECISIONS = 500;
const MAX_STITCHED_PIXELS = 16_000_000;
const CAPTURE_SETTLE_MS = 420;

const tabState = new Map();
const tabTimers = new Map();
const tabTokens = new Map();
const tabBypasses = new Map();
const recentScanCache = new Map();
let settings = { ...DEFAULT_SETTINGS };
let userSiteDecisions = {};

function buildApiHeaders(extra = {}) {
  return {
    ...(settings.apiKey ? { "X-API-Key": settings.apiKey } : {}),
    ...extra
  };
}

async function readJsonResponse(response, label) {
  const text = await response.text();
  if (!text) {
    return {};
  }
  try {
    return JSON.parse(text);
  } catch (error) {
    const preview = text.slice(0, 240).replace(/\s+/g, " ").trim();
    throw new Error(`${label} returned non-JSON response (${response.status}): ${preview || "[empty body]"}`);
  }
}

function normalizeApiBaseUrl(value) {
  return String(value || DEFAULT_SETTINGS.apiBaseUrl).trim().replace(/\/+$/, "");
}

function isScannableUrl(url) {
  return /^https?:\/\//i.test(url || "");
}

function isGmailUrl(url) {
  if (!isScannableUrl(url)) {
    return false;
  }
  try {
    return new URL(url).hostname === "mail.google.com";
  } catch (error) {
    return false;
  }
}

function normalizeUiSettings(stored) {
  const migratedProtectionEnabled = typeof stored.protectionEnabled === "boolean"
    ? stored.protectionEnabled
    : ["always", "session"].includes(stored.protectionPermissionPolicy)
      || ["always", "session"].includes(stored.detailedScreenshotPermissionPolicy);
  return {
    ...DEFAULT_SETTINGS,
    ...stored,
    apiBaseUrl: normalizeApiBaseUrl(stored.apiBaseUrl ?? DEFAULT_SETTINGS.apiBaseUrl),
    protectionEnabled: migratedProtectionEnabled,
    uiLanguage: normalizeUiLanguage(stored.uiLanguage ?? DEFAULT_SETTINGS.uiLanguage),
    whitelistRules: normalizeWhitelistRules(
      stored.whitelistRules
      ?? stored.whitelistUrls
      ?? DEFAULT_SETTINGS.whitelistRules
    )
  };
}

function normalizeHostname(hostname) {
  return String(hostname || "").trim().toLowerCase().replace(/\.+$/, "");
}

function hostnameFromUrl(url) {
  if (!isScannableUrl(url)) {
    return "";
  }
  try {
    return normalizeHostname(new URL(url).hostname);
  } catch (error) {
    return "";
  }
}

function isLocalSafeHost(hostname) {
  const normalized = normalizeHostname(hostname);
  if (!normalized) {
    return false;
  }
  if (normalized === "localhost" || normalized === "127.0.0.1" || normalized === "[::1]" || normalized === "::1") {
    return true;
  }
  if (/^127\.\d+\.\d+\.\d+$/.test(normalized)) {
    return true;
  }
  if (/^10\.\d+\.\d+\.\d+$/.test(normalized)) {
    return true;
  }
  if (/^192\.168\.\d+\.\d+$/.test(normalized)) {
    return true;
  }
  const private172 = normalized.match(/^172\.(\d+)\.\d+\.\d+$/);
  if (private172) {
    const second = Number(private172[1]);
    if (second >= 16 && second <= 31) {
      return true;
    }
  }
  return false;
}

function isLocalSafeUrl(url) {
  return isLocalSafeHost(hostnameFromUrl(url));
}

function normalizeScannableUrl(url) {
  if (!isScannableUrl(url)) {
    return "";
  }
  try {
    const parsed = new URL(url);
    parsed.hash = "";
    return parsed.toString();
  } catch (error) {
    return "";
  }
}

function normalizeWhitelistRule(rule) {
  const value = String(rule || "").trim().toLowerCase();
  if (!value) {
    return null;
  }

  if (isScannableUrl(value)) {
    try {
      const parsed = new URL(value);
      parsed.hash = "";
      return parsed.toString();
    } catch (error) {
      return null;
    }
  }

  return value
    .replace(/^\*\./, "")
    .replace(/^\.+/, "")
    .replace(/\/+$/, "");
}

function normalizeWhitelistRules(rules) {
  const unique = new Set();
  for (const rule of Array.isArray(rules) ? rules : []) {
    const normalized = normalizeWhitelistRule(rule);
    if (normalized) {
      unique.add(normalized);
    }
  }
  return Array.from(unique).sort();
}

function ruleMatchesUrl(rule, url) {
  const normalizedRule = normalizeWhitelistRule(rule);
  if (!normalizedRule) {
    return false;
  }

  if (isScannableUrl(normalizedRule)) {
    const normalizedUrl = normalizeWhitelistRule(url);
    return Boolean(normalizedUrl && normalizedUrl === normalizedRule);
  }

  const hostname = hostnameFromUrl(url);
  if (!hostname) {
    return false;
  }
  return hostname === normalizedRule || hostname.endsWith(`.${normalizedRule}`);
}

function getEffectiveWhitelistRules() {
  return normalizeWhitelistRules(settings.whitelistRules || []);
}

function normalizeWhitelistEntryFromUrl(url) {
  return normalizeScannableUrl(url) || normalizeWhitelistRule(url);
}

function isWhitelistedUrl(url) {
  return isLocalSafeUrl(url) || getEffectiveWhitelistRules().some((rule) => ruleMatchesUrl(rule, url));
}

function buildWhitelistedState(url) {
  const localSafe = isLocalSafeUrl(url);
  return {
    status: "whitelisted",
    url,
    whitelistEntry: localSafe ? hostnameFromUrl(url) : normalizeWhitelistEntryFromUrl(url),
    localSafe,
    updatedAt: Date.now()
  };
}

async function recordFeedbackEvent(kind, state, extra = {}) {
  const event = {
    id: `${Date.now()}-${Math.random().toString(36).slice(2, 10)}`,
    kind,
    createdAt: new Date().toISOString(),
    url: state?.url || "",
    summary: state?.summary || null,
    pageContext: state?.pageContext || null,
    tabId: extra.tabId || null,
    ...extra
  };

  const stored = await api.storage.local.get({ feedbackEvents: [] });
  const nextEvents = [event, ...(Array.isArray(stored.feedbackEvents) ? stored.feedbackEvents : [])]
    .slice(0, MAX_FEEDBACK_EVENTS);
  await api.storage.local.set({ feedbackEvents: nextEvents });
  return event;
}

async function submitFeedbackToBackend(event) {
  let pagePayload = null;
  if (event.tabId && event.url && isScannableUrl(event.url)) {
    try {
      pagePayload = await withTimeout(
        api.tabs.sendMessage(event.tabId, {
          type: "surffish:collect-page-payload"
        }),
        5000,
        "Timed out while collecting page DOM for feedback."
      );
    } catch (error) {
      console.warn("[SurfFish] Failed to collect page DOM for feedback.", error);
    }
  }
  const response = await fetch(`${settings.apiBaseUrl}/v1/feedback`, {
    method: "POST",
    headers: buildApiHeaders({
      "Content-Type": "application/json"
    }),
    body: JSON.stringify({
      kind: event.kind,
      source: event.source || "extension",
      url: event.url,
      source_url: pagePayload?.sourceUrl || event.url,
      html: pagePayload?.html ?? null,
      html_gzip_base64: pagePayload?.htmlGzipBase64 ?? null,
      html_encoding: pagePayload?.htmlEncoding ?? "identity",
      page_context: pagePayload?.pageContext || event.pageContext || null,
      summary: event.summary || null,
      notes: event.notes || []
    })
  });
  const payload = await readJsonResponse(response, "Feedback API");
  if (!response.ok) {
    throw new Error(payload.error || `Feedback API failed with ${response.status}`);
  }
  return payload;
}

function clearBypassIfUrlChanged(tabId, url) {
  const bypass = tabBypasses.get(tabId);
  if (bypass && bypass.url !== url) {
    tabBypasses.delete(tabId);
  }
}

function getRecentScanCache(url) {
  const key = normalizeScannableUrl(url);
  if (!key) {
    return null;
  }
  const cached = recentScanCache.get(key);
  if (!cached) {
    return null;
  }
  if ((Date.now() - cached.cachedAt) > RECENT_SCAN_TTL_MS) {
    recentScanCache.delete(key);
    return null;
  }
  return cached;
}

function setRecentScanCache(url, value) {
  const key = normalizeScannableUrl(url);
  if (!key) {
    return;
  }
  recentScanCache.set(key, {
    ...value,
    cachedAt: Date.now()
  });
}

function getBypassForTab(tabId, url) {
  const bypass = tabBypasses.get(tabId);
  if (!bypass || bypass.url !== url) {
    return null;
  }
  return bypass;
}

async function loadSettings() {
  const stored = await api.storage.local.get({
    ...DEFAULT_SETTINGS,
    detailedScreenshotPermissionPolicy: "",
    userSiteDecisions: {}
  });
  settings = normalizeUiSettings(stored);
  userSiteDecisions = stored.userSiteDecisions && typeof stored.userSiteDecisions === "object"
    ? stored.userSiteDecisions
    : {};
}

function getUserSiteDecision(url) {
  const key = normalizeScannableUrl(url);
  if (!key) {
    return null;
  }
  const entry = userSiteDecisions[key];
  if (!entry || typeof entry !== "object") {
    return null;
  }
  return {
    ...entry,
    url: key
  };
}

async function persistUserSiteDecision(url, verdict, source = "unknown") {
  const key = normalizeScannableUrl(url);
  if (!key) {
    return null;
  }
  const nextDecisions = {
    ...userSiteDecisions,
    [key]: {
      verdict,
      source,
      reportedAt: new Date().toISOString(),
      updatedAt: Date.now()
    }
  };
  const entries = Object.entries(nextDecisions)
    .sort((a, b) => Number(b[1]?.updatedAt || 0) - Number(a[1]?.updatedAt || 0))
    .slice(0, MAX_USER_SITE_DECISIONS);
  userSiteDecisions = Object.fromEntries(entries);
  await api.storage.local.set({ userSiteDecisions });
  return userSiteDecisions[key] || null;
}

async function removeUserSiteDecision(url) {
  const key = normalizeScannableUrl(url);
  if (!key || !userSiteDecisions[key]) {
    return false;
  }
  const nextDecisions = { ...userSiteDecisions };
  delete nextDecisions[key];
  userSiteDecisions = nextDecisions;
  await api.storage.local.set({ userSiteDecisions });
  return true;
}

function applyRememberedDecision(state, rememberedDecision) {
  if (!rememberedDecision) {
    return state;
  }

  const nextState = {
    ...state,
    feedback: {
      ...(state.feedback || {})
    }
  };

  if (rememberedDecision.verdict === "phishing") {
    nextState.feedback.siteReportedAt = rememberedDecision.reportedAt;
    nextState.feedback.siteReportedPersisted = true;
  }

  if (rememberedDecision.verdict === "not_phishing") {
    nextState.feedback.falsePositiveReportedAt = rememberedDecision.reportedAt;
    nextState.feedback.falsePositivePersisted = true;
    nextState.decision = {
      ...(state.decision || {}),
      ignored: true,
      ignoredAt: rememberedDecision.reportedAt,
      markedSafe: true,
      rememberedSafe: true
    };
  }

  return nextState;
}

function summarizeResult(scanResult) {
  const phishingScore = Number(scanResult.phishing_score || 0);
  return {
    prediction: scanResult.prediction || "unknown",
    riskLevel: scanResult.risk_level || "UNKNOWN",
    phishingScore,
    phishingPercent: Math.round(phishingScore * 100),
    reconstructionError: Number(scanResult.reconstruction_error || 0),
    threshold: Number(scanResult.threshold || 0),
    thresholdMargin: Number((scanResult.reconstruction_error || 0) - (scanResult.threshold || 0)),
    classifierBenignScore: Number(scanResult.classifier_benign_score || 0),
    thresholdBenignScore: Number(scanResult.threshold_benign_score || 0),
    fusedBenignScore: Number(scanResult.fused_benign_score || 0),
    errorOnlyPrediction: scanResult.error_only_prediction || "unknown",
    isPhishing: Boolean(scanResult.is_phishing),
    fullScanRecommended: Boolean(scanResult.full_scan_recommended),
    verdictSources: scanResult.verdict_sources || { specularnet: false, blacklist: false }
  };
}

function badgeAppearance(state) {
  if (!state || state.status === "idle") {
    return { text: "", color: [0, 0, 0, 0] };
  }
  if (state.status === "scanning") {
    return { text: "...", color: "#2563eb" };
  }
  if (state.status === "whitelisted") {
    return { text: "WL", color: "#0f766e" };
  }
  if (state.status === "error") {
    return { text: "ERR", color: "#6b7280" };
  }

  const riskLevel = state.summary?.riskLevel || "UNKNOWN";
  if (riskLevel === "HIGH") {
    return { text: "HI", color: "#b91c1c" };
  }
  if (riskLevel === "MEDIUM") {
    return { text: "MED", color: "#b45309" };
  }
  if (riskLevel === "LOW" && settings.badgeOnLowRisk) {
    return { text: "LOW", color: "#0f766e" };
  }
  return { text: "", color: [0, 0, 0, 0] };
}

async function applyBadge(tabId, state) {
  const appearance = badgeAppearance(state);
  await api.action.setBadgeText({ tabId, text: appearance.text });
  await api.action.setBadgeBackgroundColor({ tabId, color: appearance.color });
}

async function pushContentUpdate(tabId, state) {
  try {
    await api.tabs.sendMessage(tabId, {
      type: "surffish:scan-update",
      payload: {
        state,
        showBanner: settings.showBanner,
        blockHighRiskInterstitial: settings.blockHighRiskInterstitial,
        uiLanguage: settings.uiLanguage,
        protectionEnabled: isProtectionEnabled()
      }
    });
  } catch (error) {
    // Ignore tabs where the content script is not available yet.
  }
}

async function setTabState(tabId, nextState) {
  tabState.set(tabId, nextState);
  await applyBadge(tabId, nextState);
  await pushContentUpdate(tabId, nextState);
}

function buildErrorState(url, errorMessage) {
  return {
    status: "error",
    url,
    error: errorMessage,
    updatedAt: Date.now()
  };
}

function withTimeout(promise, ms, message) {
  return Promise.race([
    promise,
    new Promise((_, reject) => {
      setTimeout(() => reject(new Error(message)), ms);
    })
  ]);
}

function isProtectionEnabled() {
  return Boolean(settings.protectionEnabled);
}

async function setProtectionEnabled(enabled) {
  settings.protectionEnabled = Boolean(enabled);
  await api.storage.local.set({ protectionEnabled: settings.protectionEnabled });
  return settings.protectionEnabled;
}

async function clearProtectionUiForAllTabs() {
  const tabs = await api.tabs.query({});
  await Promise.allSettled(
    tabs
      .filter((tab) => typeof tab.id === "number")
      .map((tab) => setTabState(tab.id, {
        status: "idle",
        url: tab.url || "",
        updatedAt: Date.now()
      }))
  );
}

async function syncProtectionStateAfterSettingsChange() {
  if (!isProtectionEnabled() || !settings.autoScan) {
    await clearProtectionUiForAllTabs();
    return;
  }

  const activeTab = await getActiveTab();
  if (activeTab?.id && isScannableUrl(activeTab.url)) {
    scheduleScan(activeTab.id, activeTab.url, false);
  }
}

async function collectPagePayload(tabId, url) {
  console.debug("[SurfFish] Requesting DOM payload from tab.", { tabId, url });
  return withTimeout(
    api.tabs.sendMessage(tabId, {
      type: "surffish:collect-page-payload"
    }),
    5000,
    "Timed out while collecting page DOM."
  );
}

async function collectDomFeaturePayload(tabId, url) {
  console.debug("[SurfFish] Requesting DOM feature payload from tab.", { tabId, url });
  return withTimeout(
    api.tabs.sendMessage(tabId, {
      type: "surffish:collect-dom-feature-payload"
    }),
    5000,
    "Timed out while collecting page DOM features."
  );
}

async function sendFeatureScanRequest(featurePayload, extra = {}) {
  return fetch(`${settings.apiBaseUrl}/v1/scans/dom-features`, {
    method: "POST",
    headers: buildApiHeaders({
      "Content-Type": "application/json"
    }),
    body: JSON.stringify({
      source_url: featurePayload.sourceUrl,
      node_feature: featurePayload.nodeFeature ?? null,
      edge_index: featurePayload.edgeIndex ?? null,
      domain: featurePayload.domain ?? null,
      len_domain: featurePayload.lenDomain ?? null,
      page_context: featurePayload.pageContext ?? null,
      debug: false,
      ...extra
    })
  });
}

async function requestFullScanUploadUrl(filename, contentType) {
  const response = await fetch(`${settings.apiBaseUrl}/v1/uploads/presign`, {
    method: "POST",
    headers: buildApiHeaders({
      "Content-Type": "application/json"
    }),
    body: JSON.stringify({
      filename,
      content_type: contentType
    })
  });
  const payload = await readJsonResponse(response, "Presign API");
  if (!response.ok) {
    throw new Error(payload.error || `Presign API failed with ${response.status}`);
  }
  return payload;
}

async function uploadFullScanScreenshot(presign, imageBytes, contentType) {
  const response = await fetch(presign.upload_url, {
    method: presign.upload_method || "PUT",
    headers: {
      ...(presign.required_headers || {}),
      "Content-Type": contentType
    },
    body: imageBytes
  });
  if (!response.ok) {
    throw new Error(`Screenshot upload failed with ${response.status}`);
  }
}

async function createFullScanJob(pagePayload, screenshotMetadata) {
  const response = await fetch(`${settings.apiBaseUrl}/v1/jobs/full-scan`, {
    method: "POST",
    headers: buildApiHeaders({
      "Content-Type": "application/json"
    }),
    body: JSON.stringify({
      source_url: pagePayload.sourceUrl,
      html: pagePayload.html ?? null,
      html_gzip_base64: pagePayload.htmlGzipBase64 ?? null,
      html_encoding: pagePayload.htmlEncoding ?? "identity",
      page_context: pagePayload.pageContext ?? null,
      screenshot_s3_key: screenshotMetadata.key,
      screenshot_content_type: screenshotMetadata.contentType,
      screenshot_width: screenshotMetadata.width,
      screenshot_height: screenshotMetadata.height,
      screenshot_scale: screenshotMetadata.scale,
      screenshot_capture_mode: screenshotMetadata.captureMode
    })
  });
  const payload = await readJsonResponse(response, "Full Scan job API");
  if (!response.ok) {
    throw new Error(payload.error || `Full Scan job API failed with ${response.status}`);
  }
  return payload;
}

async function createEmailCheckJob(emailPayload, screenshotMetadata) {
  const response = await fetch(`${settings.apiBaseUrl}/v1/jobs/email-check`, {
    method: "POST",
    headers: buildApiHeaders({
      "Content-Type": "application/json"
    }),
    body: JSON.stringify({
      provider: emailPayload.provider || "gmail",
      page_url: emailPayload.pageUrl,
      sender_name: emailPayload.senderName || "",
      sender_email: emailPayload.senderEmail || "",
      subject: emailPayload.subject || "",
      body_text: emailPayload.bodyText || "",
      links: Array.isArray(emailPayload.links) ? emailPayload.links : [],
      attachments: Array.isArray(emailPayload.attachments) ? emailPayload.attachments : [],
      warnings: Array.isArray(emailPayload.warnings) ? emailPayload.warnings : [],
      page_context: emailPayload.pageContext || null,
      screenshot_s3_key: screenshotMetadata?.key || null,
      screenshot_content_type: screenshotMetadata?.contentType || null,
      screenshot_width: screenshotMetadata?.width || null,
      screenshot_height: screenshotMetadata?.height || null,
      screenshot_scale: screenshotMetadata?.scale || null,
      screenshot_capture_mode: screenshotMetadata?.captureMode || null
    })
  });
  const payload = await readJsonResponse(response, "Email Check job API");
  if (!response.ok) {
    throw new Error(payload.error || payload.detail || `Email Check job API failed with ${response.status}`);
  }
  return payload;
}

async function pollFullScanJob(jobId, timeoutMs = 180000) {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    const response = await fetch(
      `${settings.apiBaseUrl}/v1/jobs/${encodeURIComponent(jobId)}`,
      { headers: buildApiHeaders() }
    );
    const payload = await readJsonResponse(response, "Job status API");
    if (!response.ok) {
      throw new Error(payload.error || `Job status API failed with ${response.status}`);
    }
    if (payload.status === "completed") {
      return payload;
    }
    if (payload.status === "failed") {
      const message = payload.error?.message || "Full Scan job failed.";
      throw new Error(message);
    }
    await wait(payload.status === "escalated_hardened" ? 2500 : 1800);
  }
  throw new Error("Timed out waiting for Full Scan results.");
}

function wait(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

function buildCapturePositions(total, viewport) {
  if (total <= viewport) {
    return [0];
  }

  const positions = [];
  const last = Math.max(total - viewport, 0);
  for (let value = 0; value < last; value += viewport) {
    positions.push(value);
  }
  positions.push(last);
  return Array.from(new Set(positions));
}

function loadImage(dataUrl) {
  return new Promise((resolve, reject) => {
    const image = new Image();
    image.onload = () => resolve(image);
    image.onerror = () => reject(new Error("Failed to decode captured screenshot tile."));
    image.src = dataUrl;
  });
}

async function captureFullPageScreenshot(tabId) {
  const tab = await api.tabs.get(tabId);
  const metrics = await withTimeout(
    api.tabs.sendMessage(tabId, {
      type: "surffish:prepare-fullpage-capture"
    }),
    5000,
    "Timed out while preparing full-page capture."
  );

  try {
    if (!metrics?.viewportWidth || !metrics?.viewportHeight) {
      throw new Error("Page capture metrics were unavailable.");
    }

    const totalWidth = Math.max(Number(metrics.documentWidth || 0), Number(metrics.viewportWidth || 0));
    const totalHeight = Math.max(Number(metrics.documentHeight || 0), Number(metrics.viewportHeight || 0));
    const viewportWidth = Number(metrics.viewportWidth || 0);
    const viewportHeight = Number(metrics.viewportHeight || 0);
    const pixelCount = totalWidth * totalHeight;
    const scale = pixelCount > MAX_STITCHED_PIXELS
      ? Math.sqrt(MAX_STITCHED_PIXELS / pixelCount)
      : 1;

    const canvas = document.createElement("canvas");
    canvas.width = Math.max(1, Math.round(totalWidth * scale));
    canvas.height = Math.max(1, Math.round(totalHeight * scale));
    const context = canvas.getContext("2d");
    if (!context) {
      throw new Error("Canvas stitching context could not be created.");
    }
    context.fillStyle = "#ffffff";
    context.fillRect(0, 0, canvas.width, canvas.height);

    const xPositions = buildCapturePositions(totalWidth, viewportWidth);
    const yPositions = buildCapturePositions(totalHeight, viewportHeight);

    for (const y of yPositions) {
      for (const x of xPositions) {
        const actual = await api.tabs.sendMessage(tabId, {
          type: "surffish:set-fullpage-capture-scroll",
          x,
          y
        });
        await wait(CAPTURE_SETTLE_MS);

        const tileDataUrl = await api.tabs.captureVisibleTab(tab.windowId, { format: "png" });
        const image = await loadImage(tileDataUrl);
        const captureX = Number(actual?.x ?? x);
        const captureY = Number(actual?.y ?? y);
        const visibleWidth = Math.min(viewportWidth, Math.max(totalWidth - captureX, 1));
        const visibleHeight = Math.min(viewportHeight, Math.max(totalHeight - captureY, 1));
        const sourceWidth = image.naturalWidth * (visibleWidth / viewportWidth);
        const sourceHeight = image.naturalHeight * (visibleHeight / viewportHeight);

        context.drawImage(
          image,
          0,
          0,
          sourceWidth,
          sourceHeight,
          Math.round(captureX * scale),
          Math.round(captureY * scale),
          Math.round(visibleWidth * scale),
          Math.round(visibleHeight * scale)
        );
      }
    }

    // Temporary debugging path kept as a quick fallback if we need to validate
    // the downstream API with a smaller single-viewport image again.
    //
    // await wait(CAPTURE_SETTLE_MS);
    // const dataUrl = await api.tabs.captureVisibleTab(tab.windowId, { format: "png" });
    // const image = await loadImage(dataUrl);

    const dataUrl = canvas.toDataURL("image/jpeg", 0.88);
    const [, imageBase64 = ""] = dataUrl.split(",", 2);
    const screenshotBytes = new Uint8Array(await (await fetch(dataUrl)).arrayBuffer());
    return {
      screenshotPngBase64: imageBase64,
      screenshotBytes,
      screenshotFormat: "jpeg",
      screenshotContentType: "image/jpeg",
      screenshotWidth: canvas.width,
      screenshotHeight: canvas.height,
      screenshotScale: scale,
      screenshotCaptureMode: "scrolling-stitching"
    };
  } finally {
    await api.tabs.sendMessage(tabId, {
      type: "surffish:restore-fullpage-capture-scroll",
      x: metrics.scrollX || 0,
      y: metrics.scrollY || 0
    }).catch(() => {});
  }
}

async function captureElementScreenshot(tabId, captureRect) {
  const tab = await api.tabs.get(tabId);
  await api.tabs.sendMessage(tabId, {
    type: "surffish:prepare-email-capture"
  }).catch(() => {});

  try {
    const tileDataUrl = await api.tabs.captureVisibleTab(tab.windowId, { format: "png" });
    const image = await loadImage(tileDataUrl);
    const viewportWidth = Math.max(Number(captureRect?.viewportWidth || 0), 1);
    const viewportHeight = Math.max(Number(captureRect?.viewportHeight || 0), 1);
    const x = Math.max(0, Number(captureRect?.x || 0));
    const y = Math.max(0, Number(captureRect?.y || 0));
    const width = Math.max(1, Math.min(Number(captureRect?.width || 0), viewportWidth - x || viewportWidth));
    const height = Math.max(1, Math.min(Number(captureRect?.height || 0), viewportHeight - y || viewportHeight));
    const scaleX = image.naturalWidth / viewportWidth;
    const scaleY = image.naturalHeight / viewportHeight;

    const sourceX = Math.max(0, Math.round(x * scaleX));
    const sourceY = Math.max(0, Math.round(y * scaleY));
    const sourceWidth = Math.max(1, Math.round(width * scaleX));
    const sourceHeight = Math.max(1, Math.round(height * scaleY));

    const canvas = document.createElement("canvas");
    canvas.width = sourceWidth;
    canvas.height = sourceHeight;
    const context = canvas.getContext("2d");
    if (!context) {
      throw new Error("Canvas context could not be created for email capture.");
    }
    context.fillStyle = "#ffffff";
    context.fillRect(0, 0, canvas.width, canvas.height);
    context.drawImage(
      image,
      sourceX,
      sourceY,
      sourceWidth,
      sourceHeight,
      0,
      0,
      sourceWidth,
      sourceHeight
    );

    const dataUrl = canvas.toDataURL("image/jpeg", 0.9);
    const screenshotBytes = new Uint8Array(await (await fetch(dataUrl)).arrayBuffer());
    return {
      screenshotBytes,
      screenshotFormat: "jpeg",
      screenshotContentType: "image/jpeg",
      screenshotWidth: canvas.width,
      screenshotHeight: canvas.height,
      screenshotScale: Number(captureRect?.devicePixelRatio || 1),
      screenshotCaptureMode: "gmail-message-crop"
    };
  } finally {
    await api.tabs.sendMessage(tabId, {
      type: "surffish:restore-email-capture"
    }).catch(() => {});
  }
}

async function performDetailedCheck(tabId, allowNow = false) {
  const tab = await api.tabs.get(tabId);
  const url = tab?.url || "";
  const currentState = tabState.get(tabId);

  if (!isScannableUrl(url)) {
    return { ok: false, error: "This tab cannot be checked." };
  }

  if (!isProtectionEnabled()) {
    return { ok: false, error: "SurfFish protection is not enabled for this browser session." };
  }

  if (!allowNow) {
    return { ok: false, requiresConsent: true };
  }

  const baseState = currentState && currentState.url === url
    ? currentState
    : {
        status: "ready",
        url,
        updatedAt: Date.now()
      };

  const runningState = {
    ...baseState,
    detailedCheck: {
      status: "running",
      startedAt: new Date().toISOString(),
      updatedAt: Date.now()
    },
    updatedAt: Date.now()
  };
  await setTabState(tabId, runningState);

  try {
    const pagePayload = await collectPagePayload(tabId, url);
    if (!pagePayload?.sourceUrl || (!pagePayload.html && !pagePayload.htmlGzipBase64)) {
      throw new Error("Page snapshot was empty or incomplete.");
    }

    const screenshotPayload = await captureFullPageScreenshot(tabId);
    const uploadTarget = await requestFullScanUploadUrl(
      `full-scan-${Date.now()}.${screenshotPayload.screenshotFormat === "jpeg" ? "jpg" : screenshotPayload.screenshotFormat}`,
      screenshotPayload.screenshotContentType
    );
    await uploadFullScanScreenshot(
      uploadTarget,
      screenshotPayload.screenshotBytes,
      screenshotPayload.screenshotContentType
    );
    const job = await createFullScanJob(pagePayload, {
      key: uploadTarget.key,
      contentType: screenshotPayload.screenshotContentType,
      width: screenshotPayload.screenshotWidth,
      height: screenshotPayload.screenshotHeight,
      scale: screenshotPayload.screenshotScale,
      captureMode: screenshotPayload.screenshotCaptureMode
    });
    const payload = await pollFullScanJob(job.job_id);

    const rememberedDecision = getUserSiteDecision(url);
    const fullCheckAnalysis = payload.result?.visual_analysis || null;
    const fullCheckAnalysisError = payload.error || null;
    const fullScanSummaryPayload = {
      ...(payload.result?.specularnet || {}),
      phishing_score: payload.result?.phishing_score ?? payload.result?.specularnet?.phishing_score ?? 0,
      risk_level: payload.result?.risk_level ?? payload.result?.specularnet?.risk_level ?? "UNKNOWN",
      is_phishing: payload.result?.is_phishing ?? payload.result?.specularnet?.is_phishing ?? false
    };
    const nextState = applyRememberedDecision({
      status: "ready",
      url,
      summary: summarizeResult(fullScanSummaryPayload),
      rawResult: payload.result,
      timings: payload.result?.collection?.timings || {},
      pageContext: pagePayload.pageContext || null,
      decision: baseState.decision || null,
      detailedCheck: {
        status: "complete",
        userConsented: true,
        screenshotCaptured: true,
        jobId: job.job_id,
        analysis: fullCheckAnalysis,
        analysisError: fullCheckAnalysisError,
        completedAt: new Date().toISOString(),
        updatedAt: Date.now()
      },
      updatedAt: Date.now()
    }, rememberedDecision);

    setRecentScanCache(url, {
      summary: nextState.summary,
      rawResult: nextState.rawResult,
      timings: nextState.timings,
      pageContext: nextState.pageContext
    });
    await setTabState(tabId, nextState);
    return { ok: true, state: nextState };
  } catch (error) {
    const failedState = {
      ...baseState,
      detailedCheck: {
        status: "error",
        error: error.message,
        updatedAt: Date.now()
      },
      updatedAt: Date.now()
    };
    await setTabState(tabId, failedState);
    return { ok: false, error: error.message, state: failedState };
  }
}

async function performEmailCheck(tabId, allowNow = false, options = {}) {
  const tab = await api.tabs.get(tabId);
  const url = tab?.url || "";
  const manual = Boolean(options.manual);
  if (!isGmailUrl(url)) {
    return { ok: false, error: "This tab is not an open Gmail message." };
  }
  if (!manual && !isProtectionEnabled()) {
    return { ok: false, error: "SurfFish protection is not enabled for this browser session." };
  }
  if (!allowNow) {
    return { ok: false, requiresConsent: true };
  }

  try {
    const emailPayload = await withTimeout(
      api.tabs.sendMessage(tabId, {
        type: "surffish:collect-email-payload"
      }),
      5000,
      "Timed out while collecting the current email."
    );

    if (!emailPayload?.pageUrl || (!emailPayload?.subject && !emailPayload?.bodyText)) {
      throw new Error("The current Gmail message could not be read.");
    }

    let screenshotMetadata = null;
    if (emailPayload.captureRect) {
      const screenshotPayload = await captureElementScreenshot(tabId, emailPayload.captureRect);
      const uploadTarget = await requestFullScanUploadUrl(
        `email-check-${Date.now()}.${screenshotPayload.screenshotFormat === "jpeg" ? "jpg" : screenshotPayload.screenshotFormat}`,
        screenshotPayload.screenshotContentType
      );
      await uploadFullScanScreenshot(
        uploadTarget,
        screenshotPayload.screenshotBytes,
        screenshotPayload.screenshotContentType
      );
      screenshotMetadata = {
        key: uploadTarget.key,
        contentType: screenshotPayload.screenshotContentType,
        width: screenshotPayload.screenshotWidth,
        height: screenshotPayload.screenshotHeight,
        scale: screenshotPayload.screenshotScale,
        captureMode: screenshotPayload.screenshotCaptureMode
      };
    }

    const job = await createEmailCheckJob(emailPayload, screenshotMetadata);
    const payload = await pollFullScanJob(job.job_id);
    return {
      ok: true,
      result: payload.result || null
    };
  } catch (error) {
    return {
      ok: false,
      error: error.message || "Email analysis failed."
    };
  }
}

async function scanTab(tabId, url, options = {}) {
  if (!isScannableUrl(url)) {
    clearBypassIfUrlChanged(tabId, url);
    await setTabState(tabId, {
      status: "idle",
      url,
      updatedAt: Date.now()
    });
    return;
  }

  if (!isProtectionEnabled()) {
    clearBypassIfUrlChanged(tabId, url);
    const nextState = {
      status: "idle",
      url,
      protectionDisabled: true,
      updatedAt: Date.now()
    };
    await setTabState(tabId, nextState);
    return nextState;
  }

  const current = tabState.get(tabId);
  if (!options.force && ["ready", "whitelisted"].includes(current?.status) && current.url === url) {
    return current;
  }

  clearBypassIfUrlChanged(tabId, url);

  if (isWhitelistedUrl(url)) {
    const nextState = buildWhitelistedState(url);
    await setTabState(tabId, nextState);
    return nextState;
  }

  if (!options.force) {
    const cached = getRecentScanCache(url);
    if (cached) {
      const rememberedDecision = getUserSiteDecision(url);
      const nextState = applyRememberedDecision({
        status: "ready",
        url,
        summary: cached.summary,
        rawResult: cached.rawResult,
        timings: cached.timings,
        pageContext: cached.pageContext,
        decision: null,
        cached: true,
        cachedAt: cached.cachedAt,
        updatedAt: Date.now()
      }, rememberedDecision);
      await setTabState(tabId, nextState);
      return nextState;
    }
  }

  const scanToken = `${Date.now()}-${Math.random()}`;
  tabTokens.set(tabId, scanToken);

  await setTabState(tabId, {
    status: "scanning",
    url,
    updatedAt: Date.now()
  });

  let response;
  let payload;
  let featurePayload;
  try {
    featurePayload = await collectDomFeaturePayload(tabId, url);
  } catch (error) {
    const nextState = buildErrorState(url, `Cannot preprocess page DOM: ${error.message}`);
    if (tabTokens.get(tabId) === scanToken) {
      await setTabState(tabId, nextState);
    }
    return nextState;
  }

  if (!featurePayload?.sourceUrl) {
    const nextState = buildErrorState(url, "Page feature payload was empty or incomplete.");
    if (tabTokens.get(tabId) === scanToken) {
      await setTabState(tabId, nextState);
    }
    return nextState;
  }

  try {
    console.debug("[SurfFish] Sending DOM feature payload to scanner API.", {
      tabId,
      url,
      sourceUrl: featurePayload.sourceUrl,
      preprocessStatus: featurePayload.preprocessStatus || "unknown",
      preprocessError: featurePayload.preprocessError || null,
      nodeCountWithDummy: featurePayload.featureStats?.nodeCountWithDummy || 0,
      edgeCount: featurePayload.featureStats?.edgeCount || 0,
      domainTokenCount: featurePayload.featureStats?.domainTokenCount || 0
    });
    response = await sendFeatureScanRequest(featurePayload);
    payload = await readJsonResponse(response, "Scanner API");
    console.debug("[SurfFish] Scanner API responded.", {
      tabId,
      url,
      ok: response.ok,
      status: response.status
    });
  } catch (error) {
    const nextState = buildErrorState(url, `Cannot reach scanner API: ${error.message}`);
    if (tabTokens.get(tabId) === scanToken) {
      await setTabState(tabId, nextState);
    }
    return nextState;
  }

  if (tabTokens.get(tabId) !== scanToken) {
    return tabState.get(tabId);
  }

  if (!response.ok || !payload.result) {
    const nextState = buildErrorState(url, payload.error || `Scanner API failed with ${response.status}`);
    await setTabState(tabId, nextState);
    return nextState;
  }

  const bypass = getBypassForTab(tabId, url);
  const rememberedDecision = getUserSiteDecision(url);
  const shouldOfferFullScan = Boolean(payload.result.full_scan_recommended) && !current?.fullScanConsentOfferedAt;
  const nextState = applyRememberedDecision({
    status: "ready",
    url,
    summary: summarizeResult(payload.result),
    rawResult: payload.result,
    timings: payload.timings || {},
    pageContext: featurePayload.pageContext || null,
    detailedCheck: current?.detailedCheck || null,
    fullScanConsentOfferedAt: shouldOfferFullScan ? new Date().toISOString() : current?.fullScanConsentOfferedAt || null,
    decision: bypass
      ? {
          ignored: true,
          ignoredAt: bypass.ignoredAt
        }
      : null,
    updatedAt: Date.now()
  }, rememberedDecision);
  setRecentScanCache(url, {
    summary: nextState.summary,
    rawResult: nextState.rawResult,
    timings: nextState.timings,
    pageContext: nextState.pageContext
  });
  await setTabState(tabId, nextState);
  if (shouldOfferFullScan) {
    await api.tabs.sendMessage(tabId, {
      type: "surffish:show-full-check-consent"
    }).catch(() => {});
  }
  return nextState;
}

function scheduleScan(tabId, url, force = false) {
  const existingTimer = tabTimers.get(tabId);
  if (existingTimer) {
    clearTimeout(existingTimer);
  }

  const timerId = setTimeout(() => {
    tabTimers.delete(tabId);
    scanTab(tabId, url, { force });
  }, 450);

  tabTimers.set(tabId, timerId);
}

async function getActiveTab() {
  const [tab] = await api.tabs.query({ active: true, currentWindow: true });
  return tab || null;
}

async function leaveHighRiskPage(tabId) {
  if (!tabId) {
    return { ok: false, error: "No active tab." };
  }

  if (typeof api.tabs.goBack === "function") {
    try {
      await api.tabs.goBack(tabId);
      return { ok: true, action: "back" };
    } catch (error) {
      // Fall through to a safe blank page when the tab has no back history.
    }
  }

  await api.tabs.update(tabId, { url: "about:blank" });
  return { ok: true, action: "blank" };
}

api.runtime.onInstalled.addListener(async () => {
  const current = await api.storage.local.get(null);
  const protectionEnabled = typeof current.protectionEnabled === "boolean"
    ? current.protectionEnabled
    : ["always", "session"].includes(current.protectionPermissionPolicy)
      || ["always", "session"].includes(current.detailedScreenshotPermissionPolicy);
  await api.storage.local.set({
    ...DEFAULT_SETTINGS,
    ...current
  });
  if (protectionEnabled !== current.protectionEnabled) {
    await api.storage.local.set({ protectionEnabled });
  }
});

api.storage.onChanged.addListener((changes, areaName) => {
  if (areaName !== "local") {
    return;
  }
  const nextSettings = { ...settings };
  for (const [key, value] of Object.entries(changes)) {
    nextSettings[key] = value.newValue;
  }
  settings = normalizeUiSettings(nextSettings);
  if (changes.userSiteDecisions) {
    userSiteDecisions = changes.userSiteDecisions.newValue && typeof changes.userSiteDecisions.newValue === "object"
      ? changes.userSiteDecisions.newValue
      : {};
  }
  if (changes.protectionEnabled || changes.autoScan) {
    syncProtectionStateAfterSettingsChange().catch((error) => {
      console.warn("[SurfFish] Failed to sync protection state after settings change.", error);
    });
  }
});

api.tabs.onUpdated.addListener((tabId, changeInfo, tab) => {
  if (changeInfo.url) {
    clearBypassIfUrlChanged(tabId, changeInfo.url);
  }
  if (!settings.autoScan || !isProtectionEnabled() || changeInfo.status !== "complete") {
    return;
  }
  if (!isScannableUrl(tab.url)) {
    return;
  }
  scheduleScan(tabId, tab.url, false);
});

api.tabs.onActivated.addListener(async ({ tabId }) => {
  const tab = await api.tabs.get(tabId);
  if (!settings.autoScan || !isProtectionEnabled() || !isScannableUrl(tab.url)) {
    return;
  }
  const current = tabState.get(tabId);
  if (!current || current.url !== tab.url) {
    scheduleScan(tabId, tab.url, false);
  }
});

api.tabs.onRemoved.addListener((tabId) => {
  tabState.delete(tabId);
  tabTokens.delete(tabId);
  tabBypasses.delete(tabId);
  const timer = tabTimers.get(tabId);
  if (timer) {
    clearTimeout(timer);
    tabTimers.delete(tabId);
  }
});

api.runtime.onMessage.addListener((message, sender) => {
  if (!message || !message.type) {
    return undefined;
  }

  if (message.type === "surffish:get-scan-state") {
    return Promise.resolve(tabState.get(message.tabId) || null);
  }

  if (message.type === "surffish:get-current-tab-state") {
    return Promise.resolve({
      state: tabState.get(sender.tab?.id) || null,
      showBanner: settings.showBanner,
      blockHighRiskInterstitial: false,
      uiLanguage: settings.uiLanguage,
      protectionEnabled: isProtectionEnabled()
    });
  }

  if (message.type === "surffish:rescan-tab") {
    return api.tabs.get(message.tabId).then((tab) => scanTab(message.tabId, tab.url, { force: true }));
  }

  if (message.type === "surffish:request-detailed-check") {
    const tabId = sender.tab?.id ?? message.tabId;
    if (!tabId) {
      return Promise.resolve({ ok: false, error: "No active tab available." });
    }
    return performDetailedCheck(tabId, Boolean(message.allowNow));
  }

  if (message.type === "surffish:request-email-check") {
    const tabId = sender.tab?.id ?? message.tabId;
    if (!tabId) {
      return Promise.resolve({ ok: false, error: "No active tab available." });
    }
    return performEmailCheck(tabId, Boolean(message.allowNow), {
      manual: Boolean(message.manual)
    });
  }

  if (message.type === "surffish:set-protection-enabled") {
    return setProtectionEnabled(message.enabled).then((enabled) => ({
      ok: true,
      enabled
    }));
  }

  if (message.type === "surffish:get-protection-status") {
    return Promise.resolve({
      enabled: isProtectionEnabled()
    });
  }

  if (message.type === "surffish:ignore-high-risk") {
    const tabId = sender.tab?.id ?? message.tabId;
    const state = tabId ? tabState.get(tabId) : null;
    if (!tabId || !state?.url) {
      return Promise.resolve({ ok: false, error: "No active tab state available." });
    }

    tabBypasses.set(tabId, {
      url: state.url,
      ignoredAt: Date.now()
    });

    const nextState = {
      ...state,
      decision: {
        ignored: true,
        ignoredAt: Date.now()
      },
      updatedAt: Date.now()
    };

    return setTabState(tabId, nextState).then(() => ({
      ok: true,
      state: nextState
    }));
  }

  if (message.type === "surffish:mark-false-positive") {
    const tabId = sender.tab?.id ?? message.tabId;
    const state = tabId ? tabState.get(tabId) : null;
    if (!tabId || !state?.url) {
      return Promise.resolve({ ok: false, error: "No active tab state available." });
    }

    return recordFeedbackEvent("false_positive", state, {
      source: message.source || "unknown",
      tabId
    }).then(async (event) => {
      try {
        await submitFeedbackToBackend(event);
      } catch (error) {
        console.warn("[SurfFish] Failed to submit false-positive feedback.", error);
      }
      const storedDecision = await persistUserSiteDecision(state.url, "not_phishing", message.source || "unknown");
      tabBypasses.set(tabId, {
        url: state.url,
        ignoredAt: Date.now()
      });

      const nextState = {
        ...state,
        decision: {
          ...(state.decision || {}),
          ignored: true,
          ignoredAt: Date.now(),
          markedSafe: true
        },
        feedback: {
          ...(state.feedback || {}),
          falsePositiveReportedAt: storedDecision?.reportedAt || event.createdAt,
          falsePositivePersisted: true,
          lastEventId: event.id
        },
        updatedAt: Date.now()
      };

      return setTabState(tabId, nextState).then(() => ({
        ok: true,
        state: nextState,
        event
      }));
    });
  }

  if (message.type === "surffish:report-site") {
    const tabId = sender.tab?.id ?? message.tabId;
    const state = tabId ? tabState.get(tabId) : null;
    if (!tabId || !state?.url) {
      return Promise.resolve({ ok: false, error: "No active tab state available." });
    }

    return recordFeedbackEvent("report_site", state, {
      source: message.source || "unknown",
      tabId
    }).then(async (event) => {
      try {
        await submitFeedbackToBackend(event);
      } catch (error) {
        console.warn("[SurfFish] Failed to submit site report.", error);
      }
      const storedDecision = await persistUserSiteDecision(state.url, "phishing", message.source || "unknown");
      const nextState = {
        ...state,
        feedback: {
          ...(state.feedback || {}),
          siteReportedAt: storedDecision?.reportedAt || event.createdAt,
          siteReportedPersisted: true,
          lastEventId: event.id
        },
        updatedAt: Date.now()
      };

      return setTabState(tabId, nextState).then(() => ({
        ok: true,
        state: nextState,
        event
      }));
    });
  }

  if (message.type === "surffish:add-url-to-whitelist") {
    const tabId = sender.tab?.id ?? message.tabId;
    const state = tabId ? tabState.get(tabId) : null;
    const normalized = normalizeWhitelistEntryFromUrl(state?.url);
    if (!tabId || !normalized) {
      return Promise.resolve({ ok: false, error: "No active tab state available." });
    }

    const whitelistRules = normalizeWhitelistRules([...settings.whitelistRules, normalized]);
    settings.whitelistRules = whitelistRules;
    tabBypasses.delete(tabId);

    const nextState = buildWhitelistedState(state.url);
    return api.storage.local.set({ whitelistRules }).then(() => setTabState(tabId, nextState)).then(() => ({
      ok: true,
      state: nextState,
      whitelistRules
    }));
  }

  if (message.type === "surffish:clear-user-site-decision") {
    const tabId = sender.tab?.id ?? message.tabId;
    const state = tabId ? tabState.get(tabId) : null;
    const url = state?.url || message.url || "";
    if (!tabId || !url) {
      return Promise.resolve({ ok: false, error: "No active tab state available." });
    }

    return removeUserSiteDecision(url).then(async () => {
      tabBypasses.delete(tabId);
      const refreshedState = await scanTab(tabId, url, { force: true });
      return {
        ok: true,
        state: refreshedState
      };
    });
  }

  if (message.type === "surffish:leave-high-risk-page") {
    const tabId = sender.tab?.id;
    return leaveHighRiskPage(tabId);
  }

  if (message.type === "surffish:get-settings") {
    return Promise.resolve({
      ...settings,
      whitelistRules: settings.whitelistRules,
      effectiveWhitelistRules: getEffectiveWhitelistRules()
    });
  }

  if (message.type === "surffish:ping-api") {
    return fetch(`${settings.apiBaseUrl}/health`, { headers: buildApiHeaders() })
      .then(async (response) => ({ ok: response.ok, payload: await readJsonResponse(response, "Health API") }))
      .catch((error) => ({ ok: false, error: error.message }));
  }

  return undefined;
});

loadSettings().then(async () => {
  const activeTab = await getActiveTab();
  if (activeTab?.id && settings.autoScan && isProtectionEnabled() && isScannableUrl(activeTab.url)) {
    scheduleScan(activeTab.id, activeTab.url, false);
  }
});

