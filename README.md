# BitwardenPatch

FanCloudServer 个人维护的 Android arm64-v8a、桌面端（Windows/macOS/Linux）与浏览器扩展构建站点。
基于 [mkalmousli/BitwardenPatched](https://github.com/mkalmousli/BitwardenPatched)，保留 GPL-3.0 许可及上游归属。

## 构建策略

- ARM（159）作为权威构建主机，每 6 小时检查 Bitwarden Android 与浏览器扩展最新稳定 Release；Android 仅构建 arm64-v8a，浏览器生成 Chromium 和 Firefox ZIP。
- GitHub Actions 所有工作流仅允许手动触发（workflow_dispatch）；检查、打包和站点刷新均不响应推送、PR 或定时事件。
- 保留上游动态源码定位；匹配失败立即停止，不发布失败构建。
- 独立应用 ID `com.fan.bitwarden.patched`，可以和官方版并存。
- 构建前核对签名证书指纹；签名失败不会生成可发布版本。
- ARM 将 APK、桌面安装包、浏览器 ZIP、各自的修改后源码、签名索引和网站发布到 `https://app.12200728.xyz/bitwarden/`。
- GitHub Actions 分别提供 Android、桌面端和浏览器手动备用构建，将 APK、桌面安装包或两个浏览器 ZIP、对应源码和 SHA256SUMS 发布到本仓库 Releases；同版本重建更新 Release 附件，不删除 Release 或标签。桌面端按平台分别构建（Windows x64、macOS arm64/x64，可选 Linux x64），勾选平台后只重建缺失的平台。

## GitHub 配置

Actions Secrets：`KEYSTORE_B64`（JKS 的 Base64）、`KS_PASS`（签名密码）。
签名别名 `nanowarden`；`fingerprint.txt` 记录公开证书 SHA-256。
私钥与密码只保存在仓库外受限目录和 GitHub Actions Secrets，不能提交到 Git。

Actions Variable `SITE_URL` 控制更新源的正式 HTTPS 地址。
为空时只发布 Release；设置后生成带签名的 F-Droid 索引、APK、对应源码和下载页面，并通过受限账号部署到 ARM。
当前私有仓库使用 ARM 自有站点，不依赖 GitHub Pages；日常构建与发布由 ARM 执行。
手机添加站点的 `/repo?fingerprint=证书SHA256` 地址，不需要注册 F-Droid 论坛账号。

## 修改范围

`build_targets.py` 修改客户端的最终 `isPremium` 判断；`brand_android.py` 设置 Android 名称、包名、图标角标和 ABI 版本号；`brand_browser.py` 设置扩展名称、Firefox 独立 ID 和图标角标。
不更改加密、登录、同步或服务端权限；不授予 Bitwarden 官方云服务订阅权益。
每次发布都提供修改后的对应源码包。浏览器扩展不连接商店更新服务：Chromium 通过“加载已解压的扩展”使用，Firefox 在 `about:debugging` 临时加载。桌面端只由手动工作流构建，未做代码签名，也不会自动更新。

## 手动运行

在 Actions 中选择 **Android build and publish → Run workflow**；只在确需重建同一版本时勾选 `force`。
桌面端选择 **Desktop build and publish → Run workflow**，按勾选的平台构建安装包和修改后源码，发布 Release 后与其它平台一起渲染站点并部署到 ARM。
浏览器选择 **Browser build and publish → Run workflow**，会构建 Chromium Manifest V3、Firefox ZIP 和修改后源码，验证 manifest、ZIP、补丁与 SHA-256 后发布 Release，并保留 Android 更新源发布到 ARM 站点。
需要单独检查代码时，可手动运行 **checks → Run workflow**；普通提交和 PR 不会自动运行检查。
所有版本必须保留同一份签名密钥，手机才能覆盖更新。

## ARM 构建与部署

正式站点：`https://app.12200728.xyz/bitwarden/`；F-Droid 仓库为同路径下的 `repo`。
下载站、软件源索引、APK、插件与源码均需要独立下载账号。浏览器弹出账号密码验证；F-Droid 客户端添加源后输入同一账号密码，不能使用网页的统一登录会话代替。
下载页、软件源与安装包使用统一登录账号及站点授权；ARM 本地发布回读直接用 `BITWARDEN_SITE_LOCAL_ROOT` 读取已发布目录，不再保存下载凭据。GitHub 工作流不需要读取站点：接收程序自校验并回传发布回执。桌面安装包较大，接收程序的上传上限为 4 GiB，站点保留最近三次发布。
`DEPLOY_SSH_KEY` 是独立部署账号的密钥，只允许执行接收脚本，不允许交互式 shell 或端口转发。
`deploy/known_hosts` 固定 ARM SSH 主机公钥；部署脚本只传公开页面、索引、APK 和对应源码，不上传 `.git` 或签名配置。
GitHub 单目标发布通过 `scripts/preserve_site.py` 按 `state.json` 补齐其它目标的产物及源码：优先从本机已发布目录复制，否则从 GitHub Release 下载，逐个核对大小和 SHA-256；部署归档将 F-Droid 链接转换为普通文件。接收程序校验归档路径、仓库身份、签名索引和每个产物的 SHA-256，切换 `current` 后回传发布回执（版本清单 SHA-256、文件数和字节数），工作流据此确认线上字节与本地一致。Android、桌面端和浏览器工作流共用发布锁。
服务器接收程序校验归档路径、仓库身份、APK 和对应源码的 SHA-256，原子切换 `/srv/bitwarden-patch/current`，保留最近三次部署。
Nginx 片段 `/etc/nginx/snippets/bitwarden-patch.conf` 只开放新静态路径，其余站点权限保留。

此前因 GitHub 私有仓库资源限制迁移到 ARM；仓库公开后，ARM（159）继续承担权威定时构建：每天北京时间 00、06、12、18 时的 17 分检查上游稳定版，另加最多 10 分钟随机延迟。
构建源码快照位于 `/srv/bitwarden-patch-build/source`，Gradle、Android SDK 和官方 Bitwarden SDK 缓存位于同级目录；签名文件与密码仅保存在 `/etc/bitwarden-patch-build/`。
浏览器扩展使用项目独立的 Node.js 24 LTS：`/srv/bitwarden-patch-build/toolchains/node`；npm 缓存位于 `/srv/bitwarden-patch-build/cache/npm`，不替换系统 Node。
`bitwarden-patch-build.service` 使用 4 小时上限、构建锁和 18 GiB 内存上限，失败不会覆盖上一版站点。
ARM 成功构建后依次验证 APK 身份、ABI、ZIP 完整性与证书，验证浏览器 manifest、Firefox ID、ZIP 和对应源码补丁，生成并验签 F-Droid 索引，再发布并回读全部正式下载哈希。
手动只构建浏览器时可执行 `sudo /usr/local/libexec/bitwarden-patch-build-run --target browser`；默认不带参数会依次检查 Android 和浏览器扩展。
修改页面或 F-Droid 元数据后，可运行 `sudo /usr/local/libexec/bitwarden-patch-build-run --site-only` 重新生成并发布当前已验签产物，无需重新编译 APK。

## 本地 Windows 构建

`scripts/local_build.py v2026.11.1-bwpm` 使用项目自己的 `.tools/jdk`、`.tools/android-sdk`、`.tools/gradle-cache`，通过本机现有 7890 代理下载依赖。
本机环境为 JDK 21、Android Platform 37.0、Build Tools 36/37；签名从仓库外的受限目录读取。
官方 SDK 需要 GitHub Packages 权限。可运行 **Fetch official Android SDK dependency** 工作流，将验证后的 artifact 解压到 `.tools/sdk-maven`；本地随后无需保存长期 GitHub Token。
脚本支持复用已准备的 `work/android` 源码进行续编；升级源码版本时须准备匹配新标签的生成目录。
版本名取自官方稳定标签，安装版本号随官方版本递增，避免继承源码中的占位版本号 `1`。
