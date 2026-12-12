# BitwardenPatch

FanCloudServer 个人维护的 Android arm64-v8a、桌面端（Windows/macOS/Linux）与浏览器扩展构建站点。
基于 [mkalmousli/BitwardenPatched](https://github.com/mkalmousli/BitwardenPatched)，保留 GPL-3.0 许可及上游归属。

## 构建与下载

[GitHub Releases](https://github.com/FanCloudServer/BitwardenPatch/releases) 提供安装包、对应修改源码和 SHA256SUMS。

GitHub Actions 每六小时检查稳定版。Android（arm64-v8a）计划在北京时间 00、06、12、18 时的 17 分运行，Chromium 和 Firefox 扩展晚 10 分钟检查。实际启动时间取决于 GitHub 排队情况。相同版本、相同补丁且产物完整时跳过。桌面端保留手动选择 Windows、macOS 和 Linux 的构建方式。

Actions 中选择对应的 build and publish 工作流即可手动检查。仅需覆盖同版本时启用 force。Android 使用 KEYSTORE_B64 和 KS_PASS 两项 Actions Secrets，并校验证书与 fingerprint.txt 一致。请勿将签名材料提交到 Git。

## 修改范围


`build_targets.py` 修改客户端的最终 `isPremium` 判断；`brand_android.py` 设置 Android 名称、包名、图标角标和 ABI 版本号；`brand_browser.py` 设置扩展名称、Firefox 独立 ID 和图标角标。
不更改加密、登录、同步或服务端权限；不授予 Bitwarden 官方云服务订阅权益。
每次发布都提供修改后的对应源码包。浏览器扩展不连接商店更新服务：Chromium 通过“加载已解压的扩展”使用，Firefox 在 `about:debugging` 临时加载。桌面端只由手动工作流构建，未做代码签名，也不会自动更新。


## 开发

参见 [开发说明](docs/development.md)。可在 Actions 手动运行 checks。
