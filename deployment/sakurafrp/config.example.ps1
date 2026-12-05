# Copy to config.ps1 (ignored by Git), or set NGINX_EXE in the environment.
# Use the official nginx/Windows executable. Do not put SakuraFrp keys here.
$NginxExe = ''
$PythonExe = 'python'
# Set the absolute path to the validated deployment SQLite database, or supply
# DATABASE_URL in the environment/config.ps1. A configured path takes precedence.
# $DeploymentDatabasePath = 'C:\sakurafrp-runtime\my-project\runtime.sqlite'
# If your Windows user profile path contains non-ASCII characters, use an
# absolute ASCII-only path here, e.g. C:\sakurafrp-runtime\my-project.
# $RuntimeRoot = 'C:\sakurafrp-runtime\my-project'

# School academic-system (教务) sync. Leave JW_ZHENGFANG_BASE_URL unset to keep the
# 正方 provider disabled; the demo provider stays available for training.
# Modern 正方 portals serve /xtgl/login_slogin.html and encrypt the password with
# the portal's RSA key; legacy portals use /login.aspx with txtUserName fields.
# The adapter detects the flavour from the login page, but setting it explicitly
# avoids one extra round trip.
# $env:JW_ZHENGFANG_BASE_URL = 'https://jwxt.example.edu.cn'
# $env:JW_ZHENGFANG_FLAVOR = 'xtgl'          # auto | legacy | xtgl
# $env:JW_ZHENGFANG_CAPTCHA = 'auto'          # auto | true | false (auto: on for legacy, off for xtgl)
# $env:JW_ZHENGFANG_TIMETABLE_PATH = '/xskbcx.aspx'
# $env:JW_ZHENGFANG_TIMETABLE_GNMKDM = ''     # some portals need the menu id, e.g. N2151
