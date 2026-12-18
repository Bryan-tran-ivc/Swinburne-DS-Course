#!/bin/bash
# One-time setup: lets Claude Code run your installed KNIME headless (nothing inside the app is modified).
set -e
APP="${KNIME_APP:-/Applications/KNIME 5.12.0.app}/Contents/Eclipse"
HERE="$(cd "$(dirname "$0")" && pwd)"
H="$HOME/.claude_knime"
mkdir -p "$H/cfg/org.eclipse.equinox.simpleconfigurator" "$H/ws"
cp "$HERE/claude.knimerunner_1.0.0.jar" "$H/"
cp "$APP/configuration/config.ini" "$H/cfg/config.ini"
cp "$APP/configuration/org.eclipse.equinox.simpleconfigurator/bundles.info" "$H/cfg/org.eclipse.equinox.simpleconfigurator/bundles.info"
echo "claude.knimerunner,1.0.0,file:$H/claude.knimerunner_1.0.0.jar,4,false" >> "$H/cfg/org.eclipse.equinox.simpleconfigurator/bundles.info"
python3 -m pip install --user -q pandas numpy scipy scikit-learn statsmodels 2>/dev/null || true
echo "Setup done. Test: python3 \"$HERE/selftest.py\""
