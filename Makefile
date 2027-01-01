# Build .deb / .rpm packages with nfpm.
#
#   make deb     # -> build/dist/kasual-desktop_<version>_all.deb
#   make rpm     # -> build/dist/kasual-desktop-<version>.noarch.rpm
#   make arch    # -> build/dist/kasual-desktop-<version>-1-any.pkg.tar.zst
#   make stage   # populate build/stage/ (what gets packaged)
#   make firefox-extension  # copy the feedback cues and kasual_kit's hint bar height into the Firefox extension
#   make firefox-extension-tree DESTDIR=<dir>  # the installed Firefox extension and its native host, under <dir>
#   make clean
#
# Version is derived from git tags; pyproject.toml is a fallback for tarball builds.

# Version from git tag (e.g. v0.2.0 -> 0.2.0) when HEAD is tagged (official release).
# When HEAD is not tagged (development), use full git describe (e.g. 0.1.0-74-g9b3d5f9).
# Falls back to pyproject.toml when there's no tag / no git (tarball builds).
# CI overrides explicitly: `make VERSION=<tag> all`.
TAG_AT_HEAD := $(shell git tag --points-at HEAD 2>/dev/null | head -1)
ifneq ($(strip $(TAG_AT_HEAD)),)
VERSION ?= $(shell git describe --tags --abbrev=0 2>/dev/null | sed 's/^v//')
else
VERSION ?= $(shell git describe --tags 2>/dev/null | sed 's/^v//')
endif
ifeq ($(strip $(VERSION)),)
VERSION := $(shell grep -oP 'version\s*=\s*"\K[^"]+' pyproject.toml)
endif
# pacman's pkgver allows no hyphens: 1.3.0-27-gcf29ded -> 1.3.0.r27.gcf29ded (Arch's VCS convention).
ARCH_VERSION := $(shell printf '%s' "$(VERSION)" | sed -E 's/-([0-9]+)-g([0-9a-f]+)$$/.r\1.g\2/; s/-//g')
STAGE    := build/stage
RPM_ONLY := build/stage-rpm
DIST     := build/dist
APPROOT  := $(STAGE)/usr/share/kasual-desktop
EXT_UUID := kasual-helper@consoledesktop.org
EXTROOT  := $(STAGE)/usr/share/gnome-shell/extensions/$(EXT_UUID)
CINNAMON_EXTROOT := $(STAGE)/usr/share/cinnamon/extensions/$(EXT_UUID)
FIREFOX_EXT := packaging/firefox-extension/kasual-pad@consoledesktop.org
FIREFOX_EXT_SIGNED := packaging/firefox-extension/signed/kasual-pad@consoledesktop.org.xpi
FIREFOX_EXT_CUES := cursor select popup_open popup_close
FIREFOX_APP_ID := {ec8030f7-c20a-464f-9b0e-13a3a9e97384}
FIREFOX_EXT_DIR := /usr/share/mozilla/extensions/$(FIREFOX_APP_ID)/kasual-pad@consoledesktop.org
FIREFOX_KIT_JS := packaging/firefox-extension/kasual_kit_js.py
FIREFOX_EXT_VERSION := packaging/firefox-extension/extension_version.py
FIREFOX_NATIVE_HOST := packaging/firefox-extension/org.consoledesktop.kasual_desktop.json
FIREFOX_NATIVE_HOST_DIR := /usr/lib/mozilla/native-messaging-hosts
FIREFOX_NATIVE_HOST_DIR_LIB64 := /usr/lib64/mozilla/native-messaging-hosts
FIREFOX_NATIVE_HOST_DIRS := $(FIREFOX_NATIVE_HOST_DIR) $(FIREFOX_NATIVE_HOST_DIR_LIB64)

# What lands under /usr/share/kasual-desktop. Excludes test/dev cruft, the
# source .ts translations (only compiled .qm ship) and the app icons, which
# install into the hicolor theme instead.
RSYNC_EXCLUDES := \
	--exclude='/assets/icons' \
	--exclude='__pycache__' \
	--exclude='*.pyc' \
	--exclude='tests' \
	--exclude='tools' \
	--exclude='*.ts' \
	--exclude='.gitignore'

.PHONY: all deb rpm arch stage clean firefox-extension firefox-extension-tree

all: deb rpm arch

stage:
	@echo "==> Staging kasual-desktop $(VERSION)"
	rm -rf $(STAGE) $(RPM_ONLY)
	mkdir -p $(APPROOT)
	rsync -a $(RSYNC_EXCLUDES) src lib apps assets locale $(APPROOT)/
	cp pyproject.toml $(APPROOT)/
	printf '%s' "$(VERSION)" > $(APPROOT)/src/_version.txt
	find $(APPROOT) -type d -exec chmod 0755 {} +
	find $(APPROOT) -type f -exec chmod 0644 {} +
	install -Dm755 packaging/kasual-desktop          $(STAGE)/usr/bin/kasual-desktop
	install -Dm644 packaging/kasual-desktop.desktop  $(STAGE)/usr/share/applications/kasual-desktop.desktop
	install -Dm644 packaging/kasual-desktop-logs.desktop $(STAGE)/usr/share/applications/kasual-desktop-logs.desktop
	mkdir -p $(STAGE)/usr/share/icons
	rsync -a --chmod=D0755,F0644 assets/icons/hicolor $(STAGE)/usr/share/icons/
	# evdev gamepad access — vendor udev rule, reloaded at install by postinstall.sh.
	install -Dm644 packaging/99-kasual-desktop.rules $(STAGE)/usr/lib/udev/rules.d/99-kasual-desktop.rules
	# Keeps Steam off Sunshine's virtual-pad hidraw node, which bypasses the grab.
	install -Dm644 packaging/61-kasual-desktop-sunshine.rules $(STAGE)/usr/lib/udev/rules.d/61-kasual-desktop-sunshine.rules
	# Hides the grabbed pad from Steam for as long as kasual-vpad stands in for it.
	install -Dm644 packaging/99-kasual-desktop-held-pad.rules $(STAGE)/usr/lib/udev/rules.d/99-kasual-desktop-held-pad.rules
	install -Dm755 packaging/kasual-desktop-held-pad $(STAGE)/usr/lib/udev/kasual-desktop-held-pad
	# GNOME Shell companion extension; inert on other compositors, and each user
	# still has to `gnome-extensions enable $(EXT_UUID)`.
	install -Dm644 packaging/gnome-extension/$(EXT_UUID)/metadata.json $(EXTROOT)/metadata.json
	install -Dm644 packaging/gnome-extension/$(EXT_UUID)/extension.js  $(EXTROOT)/extension.js
	install -Dm644 packaging/gnome-extension/$(EXT_UUID)/glass.js      $(EXTROOT)/glass.js
	install -Dm644 packaging/cinnamon-extension/$(EXT_UUID)/metadata.json $(CINNAMON_EXTROOT)/metadata.json
	install -Dm644 packaging/cinnamon-extension/$(EXT_UUID)/extension.js  $(CINNAMON_EXTROOT)/extension.js
	chmod +x $(APPROOT)/apps/*/*.sh $(APPROOT)/apps/web/kasual_desktop_bridge.py
	$(MAKE) --no-print-directory firefox-extension-tree DESTDIR=$(STAGE) FIREFOX_NATIVE_HOST_DIRS=$(FIREFOX_NATIVE_HOST_DIR)
	install -Dm644 $(FIREFOX_EXT_SIGNED) $(APPROOT)/$(FIREFOX_EXT_SIGNED)
	install -Dm644 $(FIREFOX_NATIVE_HOST) $(RPM_ONLY)$(FIREFOX_NATIVE_HOST_DIR_LIB64)/$(notdir $(FIREFOX_NATIVE_HOST))

deb: stage
	@mkdir -p $(DIST)
	KASUAL_VERSION=$(VERSION) nfpm pkg -f nfpm.yaml -p deb -t $(DIST)/

rpm: stage
	@mkdir -p $(DIST)
	KASUAL_VERSION=$(VERSION) nfpm pkg -f nfpm.yaml -p rpm -t $(DIST)/

arch: stage
	@mkdir -p $(DIST)
	sed 's/^version: .*/&\nversion_schema: none/' nfpm.yaml > build/nfpm-arch.yaml
	KASUAL_VERSION=$(ARCH_VERSION) nfpm pkg -f build/nfpm-arch.yaml -p archlinux -t $(DIST)/
	python3 packaging/fix_arch_package.py $(DIST)/kasual-desktop-$(ARCH_VERSION)-1-any.pkg.tar.zst

firefox-extension-tree:
	mkdir -p $(DESTDIR)$(FIREFOX_EXT_DIR)/sounds
	rsync -a --exclude='sounds' --exclude='README.md' $(FIREFOX_EXT)/ $(DESTDIR)$(FIREFOX_EXT_DIR)/
	install -m644 $(FIREFOX_EXT_CUES:%=assets/sounds/%.wav) $(DESTDIR)$(FIREFOX_EXT_DIR)/sounds/
	python3 $(FIREFOX_KIT_JS) $(DESTDIR)$(FIREFOX_EXT_DIR)/src/kasual_kit.js
	python3 $(FIREFOX_EXT_VERSION) $(DESTDIR)$(FIREFOX_EXT_DIR)/manifest.json "$(VERSION)"
	for dir in $(FIREFOX_NATIVE_HOST_DIRS); do install -Dm644 $(FIREFOX_NATIVE_HOST) $(DESTDIR)$$dir/$(notdir $(FIREFOX_NATIVE_HOST)); done

firefox-extension:
	install -d $(FIREFOX_EXT)/sounds
	install -m644 $(FIREFOX_EXT_CUES:%=assets/sounds/%.wav) $(FIREFOX_EXT)/sounds/
	python3 $(FIREFOX_KIT_JS) $(FIREFOX_EXT)/src/kasual_kit.js

clean:
	rm -rf build $(FIREFOX_EXT)/sounds $(FIREFOX_EXT)/src/kasual_kit.js
