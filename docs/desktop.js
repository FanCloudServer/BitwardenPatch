import { downloadButton, bytes } from "./browser.js";
const $ = selector => document.querySelector(selector);

export const desktopModes = {
  windows: {name: "Windows", intro: "Windows 10/11 x64，与官方桌面客户端并存。", notes: ["未做代码签名，首次运行 SmartScreen 会提示，可选择“更多信息 → 仍要运行”。", "安装版创建开始菜单和卸载项；便携版是单个 exe，不需要安装。"]},
  macos: {name: "macOS", intro: "macOS 13 Ventura 或更高版本。", notes: ["未签名公证，首次打开请右键 → 打开，或在“系统设置 → 隐私与安全性”中放行。", "Apple Silicon 选 arm64，Intel Mac 选 x64。"]},
  linux: {name: "Linux", intro: "x64 桌面版，提供 AppImage、deb、rpm 和 tar.gz。", notes: ["AppImage 需要 chmod +x 后运行。", "deb 适用于 Debian/Ubuntu，rpm 适用于 Fedora/RHEL。"]},
};

const NAMES = {windows: "Windows", macos: "macOS", linux: "Linux"};
const SUFFIXES = [[".dmg", "dmg 磁盘映像"], [".zip", "zip 压缩包"], [".AppImage", "AppImage"],
  [".deb", "deb 安装包"], [".rpm", "rpm 安装包"], [".tar.gz", "tar.gz 压缩包"]];

export function platformOf(name) {
  const match = name.match(/-(windows|macos|linux)-(x64|arm64)-/);
  return match ? [match[1], match[2]] : null;
}

export function kindOf(name) {
  if (/Setup/i.test(name)) return "安装版";
  if (/Portable/i.test(name)) return "便携版";
  const found = SUFFIXES.find(([suffix]) => name.endsWith(suffix));
  return found ? found[1] : name;
}

// Fixed order: architecture first (Apple Silicon before Intel), then the preferred package kind.
const ARCH_ORDER = ["arm64", "x64"];
const KIND_ORDER = [/Setup/i, /Portable/i, /\.dmg$/, /\.zip$/, /AppImage$/, /\.deb$/, /\.rpm$/, /\.tar\.gz$/];

function rank(asset) {
  const arch = ARCH_ORDER.indexOf(platformOf(asset.name)[1]);
  const kind = KIND_ORDER.findIndex(pattern => pattern.test(asset.name));
  return [arch < 0 ? 9 : arch, kind < 0 ? 9 : kind, asset.name];
}

export function renderDesktop(desktop, assetUrl, label) {
  const tabs = $("#desktop-tabs");
  const panel = $("#desktop-panel");
  panel.classList.remove("skeleton");
  const files = desktop.assets.filter(asset => platformOf(asset.name) && !asset.name.endsWith("-source.tar.gz"));
  const systems = Object.keys(desktopModes).filter(os => files.some(asset => platformOf(asset.name)[0] === os));
  if (systems.length) {
    $("#hero-desktop span").innerHTML = `桌面端<small>${label(desktop.tag)} · ${systems.map(os => NAMES[os]).join(" · ")}</small>`;
  }
  const show = os => {
    const mode = desktopModes[os];
    for (const button of tabs.children) {
      button.setAttribute("aria-selected", String(button.dataset.os === os));
    }
    panel.replaceChildren();
    const intro = document.createElement("p");
    intro.className = "browser-intro";
    intro.textContent = `${mode.intro} 当前版本 ${desktop.tag}。`;
    const rows = document.createElement("div");
    rows.className = "download-stack";
    const ordered = files.filter(item => platformOf(item.name)[0] === os).sort((a, b) => {
      const [left, right] = [rank(a), rank(b)];
      return left[0] - right[0] || left[1] - right[1] || left[2].localeCompare(right[2]);
    });
    // One row per architecture, with that architecture's packages side by side; the first one is recommended.
    let row = null;
    let currentArch = null;
    for (const asset of ordered) {
      const arch = platformOf(asset.name)[1];
      if (arch !== currentArch) {
        row = document.createElement("div");
        row.className = "arch-row";
        rows.append(row);
        currentArch = arch;
      }
      row.append(downloadButton(assetUrl("desktop", asset), `${kindOf(asset.name)} · ${arch}`,
        `${desktop.tag} · ${bytes(asset.size)}`, row.children.length === 0));
    }
    const note = document.createElement("p");
    note.className = "copy-note";
    note.textContent = mode.notes.join(" ");
    panel.append(intro, rows, note);
  };
  for (const os of systems) {
    const button = document.createElement("button");
    button.type = "button";
    button.dataset.os = os;
    button.setAttribute("role", "tab");
    button.textContent = NAMES[os];
    button.onclick = () => show(os);
    tabs.append(button);
  }
  if (systems.length) show(systems[0]);
  else panel.textContent = "尚未提供桌面安装包。";
  const source = desktop.assets.find(asset => asset.name.endsWith("-source.tar.gz"));
  if (source) {
    const anchor = $("#desktop-source");
    anchor.href = assetUrl("source", source);
    anchor.textContent = `下载 ${desktop.tag} 对应源码`;
    anchor.hidden = false;
  }
}
