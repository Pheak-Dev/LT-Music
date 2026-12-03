[app]
title = LT-Music
package.name = ltmusic
package.domain = com.ltmusic

source.dir = .
source.include_exts = py,png,jpg,jpeg,kv,atlas,ttf,otf,json
source.exclude_dirs = tests, bin, .github, .buildozer, .buildozer_global, __pycache__
source.exclude_patterns = *.md, requirements.txt

version = 1.0.0

# python-for-android does not pull in dependencies automatically, so every
# runtime package is listed here (keep in sync with requirements.txt).
requirements = python3,kivy==2.3.0,kivymd==1.2.0,pillow,requests,urllib3,chardet,idna,certifi,charset-normalizer,mutagen,pyjnius

orientation = portrait
fullscreen = 0
android.presplash_color = #080A12

# INTERNET: online search and streaming
# READ_MEDIA_AUDIO / READ_EXTERNAL_STORAGE: scan local music (Android 13+ / older)
# WAKE_LOCK: keep audio playing with the screen off
android.permissions = INTERNET,ACCESS_NETWORK_STATE,READ_EXTERNAL_STORAGE,READ_MEDIA_AUDIO,WAKE_LOCK

android.api = 33
android.minapi = 24
android.ndk = 25b
android.archs = arm64-v8a
p4a.branch = v2024.01.21
android.accept_sdk_license = True
android.debug_artifact = apk
android.release_artifact = apk

[buildozer]
log_level = 2
warn_on_root = 1
