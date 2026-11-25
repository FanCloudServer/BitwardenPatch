"""Platform build commands; source checkout and artifact collection live in nano.py."""
import glob, os, re, sys, tomllib
import brand
from signing import verify
from build_utils import run, sub, HERE

def keystore():
    """Require the owner's persistent signing key; never silently generate a replacement."""
    path, pw = os.environ.get("KEYSTORE"), os.environ.get("KS_PASS")
    if not path or not pw or not os.path.isfile(path):
        raise SystemExit("Configure KEYSTORE and KS_PASS before building")
    with open(f"{HERE}/fingerprint.txt") as stream:
        verify(path, stream.read())
    return path, pw


def android(src):
    brand.android(src, sub)
    sub(src, "isPremium = profile.hasPremiumPersonally",
        r"isPremium = profile\.hasPremiumPersonally == true \|\|\s*profile\.hasPremiumFromOrganization == true,",
        "isPremium = true,")
    return compile_android(src)


def compile_android(src):
    if os.environ.get("BITWARDEN_SDK_AUTO_FETCH") == "1":
        from sdk_cache import ensure
        with open(f"{src}/gradle/libs.versions.toml", "rb") as stream:
            version = tomllib.load(stream)["versions"]["bitwardenSdk"]
        ensure(version, os.environ["BITWARDEN_SDK_MAVEN"], os.environ.get("GITHUB_TOKEN"))
    # CI authenticates to the official SDK; an isolated local Maven cache needs no credential.
    token = "local-sdk-cache" if os.environ.get("BITWARDEN_SDK_MAVEN") else os.environ['GITHUB_TOKEN']
    open(f"{src}/user.properties", "w").write(f"gitHubToken={token}\n")
    # Speed: no lint (it only checks, never changes the APK), parallel project execution, a larger heap, the build cache.
    init = f"{src}/../speed.init.gradle"
    extra = ''
    if os.environ.get("BITWARDEN_SDK_MAVEN"):
        extra = 'settingsEvaluated { s -> def repos = s.dependencyResolutionManagement.repositories; repos.exclusiveContent { forRepository { repos.maven { url = new File(System.getenv("BITWARDEN_SDK_MAVEN")).toURI() } }; filter { includeGroup "com.bitwarden" } } }\n'
    if os.environ.get("BITWARDEN_OFFLINE_MAVEN"):
        extra += 'settingsEvaluated { s -> [s.pluginManagement.repositories, s.dependencyResolutionManagement.repositories].each { repos -> def local = repos.maven { url = new File(System.getenv("BITWARDEN_OFFLINE_MAVEN")).toURI(); metadataSources { mavenPom(); gradleMetadata(); artifact() } }; repos.remove(local); repos.addFirst(local) } }\n'
    open(init, "w").write('allprojects { tasks.configureEach { if (name.startsWith("lint")) enabled = false } }\n' + extra)
    wrapper = "gradlew.bat" if sys.platform == "win32" else "./gradlew"
    heap, workers = os.environ.get("NANO_HEAP", "4g"), os.environ.get("NANO_WORKERS", "2")
    offline = ["--offline"] if os.environ.get("BITWARDEN_OFFLINE_MAVEN") else []
    run(src, wrapper, "app:assembleFdroidRelease", *offline, "--console=plain", "--info", "--stacktrace", "--build-cache", "--init-script", init,
        f"-Dorg.gradle.jvmargs=-Xmx{heap} -XX:MaxMetaspaceSize=1g -XX:+UseParallelGC", "-Pkotlin.compiler.execution.strategy=in-process",
        "-Pkotlin.incremental=false", f"--max-workers={workers}")
    ks, pw = keystore()
    signer_name = "apksigner.bat" if sys.platform == "win32" else "apksigner"
    apksigner = sorted(glob.glob(f"{os.environ['ANDROID_HOME']}/build-tools/*/{signer_name}"))[-1]
    for unsigned in glob.glob(f"{src}/app/build/outputs/apk/fdroid/release/*.apk"):
        abi = re.search(r"-(universal|x86_64|x86|armeabi-v7a|arm64-v8a)(?:-release)?(?:-unsigned)?\.apk$", unsigned)[1]
        run(src, apksigner, "sign", "--ks", ks, "--ks-pass", "env:KS_PASS", "--out", f"{src}/{abi}.apk", unsigned)
        run(src, apksigner, "verify", "--verbose", "--print-certs", f"{src}/{abi}.apk")
    return "*.apk"


def clients_premium(src):
    """The premium check lives in libs/common, shared by the browser extension and the desktop app."""
    sub(src, "hasPremiumFromAnyOrganization === true ||",
        r"profile\?\.hasPremiumFromAnyOrganization === true \|\|\s*profile\?\.hasPremiumPersonally === true", "true")
    sub(src, "!!profile?.hasPremiumPersonally", r"!!profile\?\.hasPremiumPersonally", "true")


def browser(src):
    brand.browser(src, sub)
    clients_premium(src)
    run(src, "npm", "ci")
    for flavor in ("chrome", "firefox"):
        run(src, "npm", "run", f"dist:{flavor}", "--prefix", "apps/browser")
    return "apps/browser/dist/*.zip"


def desktop(src):
    """Windows, Linux and macOS builds; each CI job builds its own platform/arch natively (NANO_PLATFORM, e.g. windows-arm64)."""
    plat = os.environ.get("NANO_PLATFORM") or {"win32": "windows-x64", "darwin": "macos-arm64"}.get(sys.platform, "linux-x64")
    osname, arch = plat.split("-")
    brand.desktop(src, sub)
    clients_premium(src)
    app = f"{src}/apps/desktop"
    run(src, "npm", "ci")
    run(app, "npm", "run", "build-native")
    run(app, "npm", "run", "build:oss")
    targets = {"linux": ["--linux", "deb", "rpm", "AppImage", "tar.gz"], "windows": ["--win", "nsis", "portable"], "macos": ["--mac", "dmg", "zip"]}[osname]
    run(app, "npx", "electron-builder", *targets, f"--{arch}", "-p", "never")
    return "apps/desktop/dist/*.@(exe|AppImage|deb|rpm|dmg|zip|tar.gz)"


