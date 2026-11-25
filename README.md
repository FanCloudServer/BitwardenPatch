# BitwardenPatch

FanCloudServer 个人维护的 Android arm64-v8a 构建与 F-Droid 更新源。
基于 [mkalmousli/BitwardenPatched](https://github.com/mkalmousli/BitwardenPatched)，保留 GPL-3.0 许可及上游归属。

## 自动构建

- 每 6 小时检查 Bitwarden Android 最新稳定 Release，仅构建 arm64-v8a。
- 保留上游动态源码定位；匹配失败立即停止，不发布失败构建。
- 独立应用 ID `com.x8bit.bitwarden.patched`，可以和官方版并存。
- 构建前核对签名证书指纹；签名失败不会生成可发布版本。
- 发布 APK、修改后的对应源码包和完整 SHA256SUMS 到本仓库 Releases。
- 同版本重建更新 Release 附件，不删除 Release 或标签。

## GitHub 配置

Actions Secrets：`KEYSTORE_B64`（JKS 的 Base64）、`KS_PASS`（签名密码）。
签名别名 `nanowarden`；`fingerprint.txt` 记录公开证书 SHA-256。
私钥与密码只保存在仓库外受限目录和 GitHub Actions Secrets，不能提交到 Git。

Actions Variable `SITE_URL` 控制更新源的正式 HTTPS 地址。
为空时只发布 Release；设置后生成带签名的 F-Droid 索引及下载页面到 `gh-pages` 分支。
私有仓库使用 GitHub Pages 需要相应付费套餐，也可把生成的静态站部署到自有服务器。
手机添加站点的 `/repo?fingerprint=证书SHA256` 地址，不需要注册 F-Droid 论坛账号。

## 修改范围

`build_targets.py` 修改客户端的最终 `isPremium` 判断；`brand_android.py` 设置名称、包名、图标角标和 ABI 版本号。
不更改加密、登录、同步或服务端权限；不授予 Bitwarden 官方云服务订阅权益。
每个 Release 附带修改后的对应源码包。浏览器和桌面构建代码作为上游历史保留，自动流水线不运行它们。

## 手动运行

在 Actions 中选择 **Android build and publish → Run workflow**；只在确需重建同一版本时勾选 `force`。
所有版本必须保留同一份签名密钥，手机才能覆盖更新。

## ARM 网站部署

正式站点：`https://app.12200728.xyz/bitwarden/`；F-Droid 仓库为同路径下的 `repo`。
`DEPLOY_SSH_KEY` 是独立部署账号的密钥，只允许执行接收脚本，不允许交互式 shell 或端口转发。
`deploy/known_hosts` 固定 ARM SSH 主机公钥；部署脚本只传公开页面、索引和 APK，不上传 `.git` 或签名配置。
服务器接收程序校验归档路径、仓库身份和 APK SHA-256，原子切换 `/srv/bitwarden-patch/current`，保留最近三次部署。
Nginx 片段 `/etc/nginx/snippets/bitwarden-patch.conf` 只开放新静态路径，其余站点权限保留。

## 本地 Windows 构建

`scripts/local_build.py v2026.11.1-bwpm` 使用项目自己的 `.tools/jdk`、`.tools/android-sdk`、`.tools/gradle-cache`，通过本机现有 7890 代理下载依赖。
本机环境为 JDK 21、Android Platform 37.0、Build Tools 36/37；签名从仓库外的受限目录读取。
官方 SDK 需要 GitHub Packages 权限。可运行 **Fetch official Android SDK dependency** 工作流，将验证后的 artifact 解压到 `.tools/sdk-maven`；本地随后无需保存长期 GitHub Token。
脚本支持复用已准备的 `work/android` 源码进行续编；升级源码版本时须准备匹配新标签的生成目录。
版本名取自官方稳定标签，安装版本号随官方版本递增，避免继承源码中的占位版本号 `1`。
