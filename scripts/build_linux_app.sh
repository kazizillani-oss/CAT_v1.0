#!/usr/bin/env bash
# Build Linux desktop launcher tarballs (and optional AppImage when appimagetool is installed)
# for CAT CLI and CAT Browser.
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DIST_DIR="${REPO_ROOT}/dist/linux"
VERSION="${CAT_VERSION:-1.0.0}"

rm -rf "${DIST_DIR}"
mkdir -p "${DIST_DIR}/cat-suite/bin" "${DIST_DIR}/cat-suite/share/applications" "${DIST_DIR}/cat-suite/share/icons/hicolor/256x256/apps"

cat > "${DIST_DIR}/cat-suite/bin/cat-browser" <<'EOF'
#!/usr/bin/env bash
exec python3 -m calc_terminal.browser_gui "$@"
EOF
chmod +x "${DIST_DIR}/cat-suite/bin/cat-browser"

cat > "${DIST_DIR}/cat-suite/bin/cat-cli" <<'EOF'
#!/usr/bin/env bash
exec python3 -m calc_terminal.cli "$@"
EOF
chmod +x "${DIST_DIR}/cat-suite/bin/cat-cli"

if [ -f "${REPO_ROOT}/calc_terminal/cat_browser.png" ]; then
    cp "${REPO_ROOT}/calc_terminal/cat_browser.png" \
       "${DIST_DIR}/cat-suite/share/icons/hicolor/256x256/apps/cat-browser.png"
fi

cat > "${DIST_DIR}/cat-suite/share/applications/cat-browser.desktop" <<'EOF'
[Desktop Entry]
Type=Application
Name=CAT Browser
Comment=Lightweight Agent-Ready Web Browser (WebKitGTK)
Exec=cat-browser %U
Icon=cat-browser
Categories=Network;WebBrowser;
MimeType=text/html;x-scheme-handler/http;x-scheme-handler/https;
Terminal=false
EOF

cat > "${DIST_DIR}/cat-suite/share/applications/cat-cli.desktop" <<'EOF'
[Desktop Entry]
Type=Application
Name=CAT CLI
Comment=Coding Agent Terminal
Exec=cat-cli
Icon=utilities-terminal
Categories=Development;TerminalEmulator;
Terminal=true
EOF

tar -C "${DIST_DIR}" -czf "${DIST_DIR}/CAT-Suite-${VERSION}-linux.tar.gz" cat-suite
echo "Built Linux tarball: ${DIST_DIR}/CAT-Suite-${VERSION}-linux.tar.gz"

if command -v appimagetool >/dev/null 2>&1; then
    APPDIR="${DIST_DIR}/CATBrowser.AppDir"
    mkdir -p "${APPDIR}/usr/bin"
    cp "${DIST_DIR}/cat-suite/bin/cat-browser" "${APPDIR}/usr/bin/cat-browser"
    cp "${DIST_DIR}/cat-suite/share/applications/cat-browser.desktop" "${APPDIR}/cat-browser.desktop"
    [ -f "${REPO_ROOT}/calc_terminal/cat_browser.png" ] && cp "${REPO_ROOT}/calc_terminal/cat_browser.png" "${APPDIR}/cat-browser.png"
    cat > "${APPDIR}/AppRun" <<'EOF'
#!/usr/bin/env bash
HERE="$(dirname "$(readlink -f "$0")")"
exec "${HERE}/usr/bin/cat-browser" "$@"
EOF
    chmod +x "${APPDIR}/AppRun"
    appimagetool "${APPDIR}" "${DIST_DIR}/CAT-Browser-${VERSION}-x86_64.AppImage"
fi
