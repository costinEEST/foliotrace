#!/bin/sh
installer="$(dirname "$0")/scripts/setup.sh"
if [ -f "$installer" ]; then
    sh "$installer" "$@"
    status=$?
else
    installer=$(mktemp "${TMPDIR:-/tmp}/foliotrace-setup.XXXXXXXX") || exit 1
    if curl -fLSs --retry 2 -o "$installer" \
        https://raw.githubusercontent.com/costinEEST/foliotrace/main/scripts/setup.sh; then
        sh "$installer" "$@"
        status=$?
    else
        printf '%s\n' 'Cannot retrieve the installer. Check access to GitHub or download and extract the project while signed in.' >&2
        status=1
    fi
    rm -f "$installer"
fi
if [ "$status" -ne 0 ] && [ "$status" -ne 130 ]; then
    printf '\nSetup did not finish. Press Return to close. '
    read -r ignored
fi
exit "$status"
