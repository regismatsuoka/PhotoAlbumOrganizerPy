[app]
title = Photo Album Organizer
package.name = photoalbumorganizer
package.domain = org.photoalbumorganizer
source.dir = ../..
source.include_exts = py,json,png
version = 0.1.0
requirements = python3,kivy==2.3.1,pillow,pyjnius
orientation = landscape
android.permissions = READ_EXTERNAL_STORAGE,WRITE_EXTERNAL_STORAGE
android.api = 34
android.minapi = 24
android.ndk = 25b
android.archs = arm64-v8a, x86_64
android.gradle_dependencies = androidx.documentfile:documentfile:1.0.1
android.entrypoint = photo_album_organizer.ui.app:main
android.allow_backup = False

[buildozer]
log_level = 2
warn_on_root = 1
