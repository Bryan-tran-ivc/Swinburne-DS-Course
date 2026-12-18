#!/bin/bash
# knime_run_mac.sh -workflow=<dir> -out=<dir>   (runs KNIME 5.12 headless with the claude.knimerunner plugin)
APP="${KNIME_APP:-/Applications/KNIME 5.12.0.app}/Contents/Eclipse"
H="$HOME/.claude_knime"
JAVA=$(ls -d "$APP"/plugins/org.knime.binary.jre.macosx.*/jre/Contents/Home/bin/java | head -1)
LAUNCHER=$(ls "$APP"/plugins/org.eclipse.equinox.launcher_*.jar | head -1)
VMARGS=()
while IFS= read -r l; do VMARGS+=("$l"); done < <(sed -n '/^-vmargs$/,$p' "$APP/knime.ini" | tail -n +2 | grep -v -E '^-XstartOnFirstThread|^-Xdock|smallFonts|^-Xmx|CompileCommand')
"$JAVA" -Xmx4g "${VMARGS[@]}" -Djava.awt.headless=true -jar "$LAUNCHER" -install "$APP" -configuration "$H/cfg" -clean \
  -data "$H/ws" -nosplash -consoleLog -application claude.knimerunner.run "$@" 2>&1 | grep -v -E "Unresolved requirement|Could not resolve module|^\s*$"
