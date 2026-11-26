import { downloadButton, renderBrowser } from "./browser.js";
const $ = selector => document.querySelector(selector);
const baseUrl = new URL(location.href);
const assetUrl = (directory, asset) => new URL(asset.name, new URL(`${directory}/`, baseUrl)).href;
const label = tag => tag.replace(/^browser-/, "").replace(/^v/, "");
const bytes = size => size >= 1048576 ? `${(size / 1048576).toFixed(1)} MB` : `${Math.max(1, Math.round(size / 1024))} KB`;
let versionData;
function renderVersions(target, host) {
  host.replaceChildren();
  host.classList.remove("skeleton");
  const entries = versionData[target] || [];
  if (!entries.length) {
    host.textContent = "暂无已发布版本。";
    return;
  }
  entries.forEach((entry, index) => {
    const details = document.createElement("details");
    details.className = "release";
    details.open = index === 0;
    const summary = document.createElement("summary");
    const title = document.createElement("span");
    title.textContent = `${target === "android" ? "Android" : "浏览器"} ${label(entry.tag)}`;
    const meta = document.createElement("small");
    meta.textContent = `${new Date(entry.built).toLocaleDateString("zh-CN")}${index === 0 ? " · 最新" : ""}`;
    summary.append(title, meta);
    const table = document.createElement("table");
    for (const asset of entry.assets) {
      const row = document.createElement("tr");
      const file = document.createElement("td");
      const link = document.createElement("a");
      const directory = asset.name.endsWith(".apk") ? "repo" : asset.name.endsWith(".zip") ? "browser" : "source";
      link.href = assetUrl(directory, asset);
      link.textContent = asset.name;
      file.append(link);
      const size = document.createElement("td");
      size.textContent = bytes(asset.size);
      row.append(file, size);
      table.append(row);
    }
    details.append(summary, table);
    host.append(details);
  });
}
async function init() {
  let repository;
  try {
    [versionData, repository] = await Promise.all([
      fetch("data/versions.json").then(response => response.json()),
      fetch("repository.json").then(response => response.json()),
    ]);
  } catch {
    $("#downloads").textContent = "暂时无法读取版本信息，请稍后刷新。";
    $("#browser-panel").textContent = "暂时无法读取浏览器扩展版本。";
    return;
  }
  const android = versionData.android?.[0];
  const apk = android?.assets.find(asset => asset.name.endsWith("-arm64-v8a.apk"));
  const host = $("#downloads");
  host.replaceChildren();
  host.classList.remove("skeleton");
  if (apk) {
    host.append(downloadButton(assetUrl("repo", apk), "下载 Android APK", `${label(android.tag)} · arm64-v8a · ${bytes(apk.size)}`));
    $("#hero-android").href = assetUrl("repo", apk);
    $("#hero-android span").innerHTML = `Android<small>${label(android.tag)} · arm64-v8a</small>`;
    $("#apk-hash").textContent = apk.sha256;
    const source = android.assets.find(asset => asset.name.endsWith("-source.tar.gz"));
    if (source) {
      const androidSource = $("#source");
      androidSource.href = assetUrl("source", source);
      androidSource.textContent = `下载 ${android.tag} 对应源码`;
      androidSource.hidden = false;
    }
  } else {
    host.textContent = "Android 版本尚在构建。";
  }
  $("#fdroid").href = repository.url;
  $("#address").textContent = repository.url;
  $("#fingerprint").textContent = repository.fingerprint;
  $("#copy-fdroid").onclick = async () => {
    await navigator.clipboard.writeText(repository.url);
    $("#copy-fdroid span").textContent = "已复制";
    setTimeout(() => { $("#copy-fdroid span").textContent = "复制地址"; }, 1400);
  };
  const browser = versionData.browser?.[0];
  if (browser) {
    renderBrowser(browser, {
      chromium: browser.assets.find(asset => asset.name.endsWith("-dist-chrome.zip")),
      firefox: browser.assets.find(asset => asset.name.endsWith("-dist-firefox.zip")),
      source: browser.assets.find(asset => asset.name.endsWith("-source.tar.gz")),
    }, assetUrl);
  } else {
    $("#browser-panel").classList.remove("skeleton");
    $("#browser-panel").textContent = "浏览器扩展尚在构建。";
  }
  renderVersions("android", $("#android-versions"));
  renderVersions("browser", $("#browser-versions"));
}
init();
