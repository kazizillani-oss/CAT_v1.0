#!/usr/bin/env bash
# Build native macOS .app bundles and .dmg disk images for CAT CLI and CAT Browser.
# Must be executed on macOS (uses `hdiutil` and optionally `sips` / `iconutil`).
set -euo pipefail

if [ "$(uname -s)" != "Darwin" ]; then
    echo "ERROR: macOS .dmg packaging requires macOS (hdiutil)." >&2
    exit 1
fi

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DIST_DIR="${REPO_ROOT}/dist/macos"
VERSION="${CAT_VERSION:-1.0.0}"
PYTHON_BIN="${PYTHON_BIN:-python3}"

rm -rf "${DIST_DIR}"
mkdir -p "${DIST_DIR}/staging_browser" "${DIST_DIR}/staging_cli"

make_icns() {
    local png_src="$1"
    local icns_out="$2"
    if [ ! -f "${png_src}" ] || ! command -v sips >/dev/null 2>&1 || ! command -v iconutil >/dev/null 2>&1; then
        return 0
    fi
    local iconset="${DIST_DIR}/tmp.iconset"
    rm -rf "${iconset}"
    mkdir -p "${iconset}"
    for sz in 16 32 128 256 512; do
        sips -z "${sz}" "${sz}" "${png_src}" --out "${iconset}/icon_${sz}x${sz}.png" >/dev/null 2>&1 || true
        dbl=$((sz * 2))
        sips -z "${dbl}" "${dbl}" "${png_src}" --out "${iconset}/icon_${sz}x${sz}@2x.png" >/dev/null 2>&1 || true
    done
    iconutil -c icns "${iconset}" -o "${icns_out}" >/dev/null 2>&1 || true
    rm -rf "${iconset}"
}

build_app_bundle() {
    local stage="$1"
    local app_name="$2"
    local bundle_id="$3"
    local exec_body="$4"
    local png_icon="$5"

    local app="${stage}/${app_name}.app"
    mkdir -p "${app}/Contents/MacOS" "${app}/Contents/Resources"
    cat > "${app}/Contents/Info.plist" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>CFBundleName</key><string>${app_name}</string>
  <key>CFBundleDisplayName</key><string>${app_name}</string>
  <key>CFBundleIdentifier</key><string>${bundle_id}</string>
  <key>CFBundleVersion</key><string>${VERSION}</string>
  <key>CFBundleShortVersionString</key><string>${VERSION}</string>
  <key>CFBundleExecutable</key><string>launcher</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>CFBundleIconFile</key><string>app.icns</string>
  <key>NSHighResolutionCapable</key><true/>
</dict>
</plist>
EOF
    cat > "${app}/Contents/MacOS/launcher" <<EOF
#!/usr/bin/env bash
${exec_body}
EOF
    chmod +x "${app}/Contents/MacOS/launcher"
    make_icns "${png_icon}" "${app}/Contents/Resources/app.icns"
    ln -sf /Applications "${stage}/Applications"
}

build_app_bundle \
    "${DIST_DIR}/staging_browser" \
    "CAT Browser" \
    "io.catx.browser" \
    "exec \"${PYTHON_BIN}\" -m calc_terminal.browser_gui \"\$@\"" \
    "${REPO_ROOT}/calc_terminal/cat_browser.png"

build_app_bundle \
    "${DIST_DIR}/staging_cli" \
    "CAT CLI" \
    "io.catx.cli" \
    "open -a Terminal --args bash -lc 'cd \"\$HOME\" && exec \"${PYTHON_BIN}\" -m calc_terminal.cli'" \
    "${REPO_ROOT}/calc_terminal/web/static/icons/icon-512.png"

hdiutil create -volname "CAT Browser ${VERSION}" \
    -srcfolder "${DIST_DIR}/staging_browser" \
    -ov -format UDZO "${DIST_DIR}/CAT-Browser-${VERSION}-macOS.dmg"

hdiutil create -volname "CAT CLI ${VERSION}" \
    -srcfolder "${DIST_DIR}/staging_cli" \
    -ov -format UDZO "${DIST_DIR}/CAT-CLI-${VERSION}-macOS.dmg"

echo "Built macOS DMGs:"
ls -lh "${DIST_DIR}"/*.dmg
