const $ = selector => document.querySelector(selector);

export const browserModes = {
  firefox: {
    name: "Firefox",
    intro: "Firefox 通过临时附加组件方式加载，重启浏览器后可能需要重新载入。",
    steps: ["下载 Firefox ZIP。", "打开 about:debugging#/runtime/this-firefox。", "选择“临时载入附加组件”。", "选取 ZIP 中的 manifest.json。"],
  },
  chrome: {
    name: "Chrome",
    intro: "Chrome 通过开发者模式加载已解压扩展。",
    steps: ["下载 Chromium ZIP 并解压。", "打开 chrome://extensions。", "开启“开发者模式”。", "点击“加载已解压的扩展”，选择解压目录。"],
  },
  brave: {
    name: "Brave",
    intro: "Brave 使用与 Chrome 相同的 Chromium 扩展包。",
    steps: ["下载 Chromium ZIP 并解压。", "打开 brave://extensions。", "开启“开发者模式”。", "点击“加载已解压的扩展”，选择解压目录。"],
  },
  edge: {
    name: "Edge",
    intro: "Edge 使用与 Chrome 相同的 Chromium 扩展包。",
    steps: ["下载 Chromium ZIP 并解压。", "打开 edge://extensions。", "开启“开发人员模式”。", "点击“加载解压缩的扩展”，选择解压目录。"],
  },
};

export function bytes(size) {
  return size >= 1048576 ? `${(size / 1048576).toFixed(1)} MB` : `${Math.max(1, Math.round(size / 1024))} KB`;
}

export function downloadButton(href, title, detail, primary = true) {
  const anchor = document.createElement("a");
  anchor.className = primary ? "btn full" : "btn alt full";
  anchor.href = href;
  const span = document.createElement("span");
  const strong = document.createElement("strong");
  strong.textContent = title;
  const small = document.createElement("small");
  small.textContent = detail;
  span.append(strong, small);
  anchor.append(span);
  return anchor;
}

export function renderBrowser(browser, assets, assetUrl) {
  const tabs = $("#browser-tabs");
  const panel = $("#browser-panel");
  panel.classList.remove("skeleton");
  $("#hero-browser span").innerHTML = `浏览器扩展<small>${browser.tag} · Chromium + Firefox</small>`;
  const show = key => {
    const mode = browserModes[key];
    const asset = key === "firefox" ? assets.firefox : assets.chromium;
    for (const button of tabs.children) {
      button.setAttribute("aria-selected", String(button.dataset.key === key));
    }
    panel.replaceChildren();
    const intro = document.createElement("p");
    intro.className = "browser-intro";
    intro.textContent = `${mode.intro} 当前版本 ${browser.tag}。`;
    const steps = document.createElement("ol");
    steps.className = "steps";
    for (const text of mode.steps) {
      const item = document.createElement("li");
      item.textContent = text;
      steps.append(item);
    }
    panel.append(intro, steps);
    if (asset) {
      panel.append(downloadButton(assetUrl("browser", asset), `下载 ${mode.name} ZIP`, `${browser.tag} · ${bytes(asset.size)}`));
    }
    const note = document.createElement("p");
    note.className = "copy-note";
    note.textContent = "未上架商店，不会自动更新；浏览器重启后的行为取决于浏览器策略。";
    panel.append(note);
  };
  for (const [key, mode] of Object.entries(browserModes)) {
    const button = document.createElement("button");
    button.type = "button";
    button.dataset.key = key;
    button.setAttribute("role", "tab");
    button.textContent = mode.name;
    button.onclick = () => show(key);
    tabs.append(button);
  }
  show("chrome");
  if (assets.source) {
    const source = $("#browser-source");
    source.href = assetUrl("source", assets.source);
    source.textContent = `下载 ${browser.tag} 对应源码`;
    source.hidden = false;
  }
}
