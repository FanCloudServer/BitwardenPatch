const NAMES = {android: "Android", browser: "浏览器", desktop: "桌面端"};

const directory = (target, name) => name.endsWith("-source.tar.gz") ? "source"
  : target === "android" ? "repo" : target === "browser" ? "browser" : "desktop";

const bytes = size => size >= 1048576 ? `${(size / 1048576).toFixed(1)} MB` : `${Math.max(1, Math.round(size / 1024))} KB`;

export function renderVersions(target, host, data, assetUrl, label) {
  host.replaceChildren();
  host.classList.remove("skeleton");
  const entries = data[target] || [];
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
    title.textContent = `${NAMES[target] || target} ${label(entry.tag)}`;
    const meta = document.createElement("small");
    meta.textContent = `${new Date(entry.built).toLocaleDateString("zh-CN")}${index === 0 ? " · 最新" : ""}`;
    summary.append(title, meta);
    const table = document.createElement("table");
    for (const asset of entry.assets) {
      const row = document.createElement("tr");
      const file = document.createElement("td");
      const link = document.createElement("a");
      link.href = assetUrl(directory(target, asset.name), asset);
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
