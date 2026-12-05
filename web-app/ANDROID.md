# Android APK 构建

本项目继续使用现有 Vue/Vite 前端，并通过 Capacitor 打包为 Android 应用。Web 开发和部署流程保持不变。

## 环境

- Node.js 22+
- Android Studio 2025.2.1 或更新版本，且需要 **JDK 21–24**：低于 21 会以 `invalid source release: 21` 失败；**25 及以上 Gradle 8.14.3 无法运行**（报 `Unsupported class file major version 69`）
- Android SDK（API 24 或更新版本）
- 构建盘可用空间：首次构建至少 2 GB（需下载解压 Gradle），已有 `%USERPROFILE%\.gradle\wrapper\dists` 缓存的增量构建至少 800 MB。磁盘写满会产生 `ENOSPC` 和损坏的 Gradle zip（报 `zip END header not found`），需清理临时文件后重下

`npm run android:apk` 会扫描 `ANDROID_STUDIO_JBR`、`JAVA_HOME`、Android Studio 自带 JBR、`~/.jdks` 与 `Program Files\Java`，挑出版本落在 **21–24** 的 JDK（优先低版本）并写入 `JAVA_HOME`，不受旧 `JAVA_HOME` 干扰；并在启动前校验 `.env.android`、磁盘余量和 SDK 路径，缺项直接报错。找不到窗口内 JDK 时会列出所有已发现的 JDK 版本，而不是笼统报错。

## 配置后端地址

复制 `.env.android.example` 为 `.env.android`，将六个 `VITE_*_API_BASE_URL` 的 IP 改成手机可访问的服务地址。示例端口对应本项目六个后端服务。真机不能使用 `localhost` 指向电脑；Android 模拟器可使用 `10.0.2.2` 访问宿主机。在同一局域网调试时可填电脑局域网 IP，正式发布建议使用 HTTPS 域名。不要把密钥写入前端环境变量。

后端所有服务的 `CORS_ALLOW_ORIGINS` 还需包含应用来源：HTTPS API 配置使用 `https://localhost`；本地 HTTP 调试配置会自动切换应用来源为 `http://localhost`。本机联调可在启动服务前设置 `LOCAL_SERVICE_HOST=0.0.0.0` 及对应的 `CORS_ALLOW_ORIGINS`，并允许手机连接电脑的服务端口。HTTP 仅用于调试，正式 APK 使用 HTTPS。

## 构建调试 APK

```powershell
Copy-Item .env.android.example .env.android
# 编辑 .env.android 后：
npm run android:apk
```

APK 输出在 `android/app/build/outputs/apk/debug/app-debug.apk`。也可在 Android Studio 打开 `android/`，连接设备后运行。

每次修改前端后重新运行 `npm run android:sync`，再从 Android Studio 构建/运行。

## 签名 release APK

release 包必须有签名，否则无法安装/分发。签名材料**不入库**（`android/.gitignore` 已忽略 `*.jks`、`keystore/`、`keystore.properties`）：

```
android/keystore/zhixue-release.jks   # 密钥库，务必备份
android/keystore.properties           # 指向 keystore 与口令，本地保存
```

`keystore.properties` 格式：

```properties
storeFile=keystore/zhixue-release.jks
storePassword=********
keyAlias=zhixue
keyPassword=********
```

已有材料后直接构建：

```powershell
npm run android:apk:release
```

产物 `android/app/build/outputs/apk/release/app-release.apk`，脚本会先校验 `keystore.properties` 是否存在，缺失直接报错而不是产出未签名包。校验签名：

```powershell
& "$env:LOCALAPPDATA\Android\Sdk\build-tools\36.0.0\apksigner.bat" verify --print-certs android\app\build\outputs\apk\release\app-release.apk
```

首次生成密钥库（口令自行保管，丢失后无法覆盖升级已发布的包）：

```powershell
& "C:\Program Files\Android\Android Studio\jbr\bin\keytool.exe" -genkeypair -v `
  -keystore android\keystore\zhixue-release.jks -alias zhixue `
  -keyalg RSA -keysize 2048 -validity 10000 -storetype PKCS12 `
  -dname "CN=Zhixue Platform, O=Zhixue, C=CN"
```

### release 包的明文 HTTP 限制

Android 9+ 默认禁止明文 HTTP。`build-android.ps1 -Release` 会按 `.env.android` 自动生成 `app/src/release/res/xml/network_security_config.xml`：

- 后端地址全是 `https://` → 只允许 HTTPS（默认安全姿态）；
- 含 `http://` 主机 → 仅对这些主机放行明文，并打印警告。

也就是说 release 包在局域网 HTTP 后端下也能跑通，但这只用于联调；**对外分发前必须换成 HTTPS 域名**，否则等于把明文例外带进正式包。debug 包使用 `app/src/debug/res/xml/network_security_config.xml`（整体允许明文），与 release 策略互不影响。
