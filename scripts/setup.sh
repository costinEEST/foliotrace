#!/bin/sh
set -u

case "${XDG_DATA_HOME:-}" in
    /*) data_dir="$XDG_DATA_HOME/foliotrace" ;;
    *) data_dir="$HOME/.local/share/foliotrace" ;;
esac
log_dir="$data_dir/logs"
if ! (umask 077 && mkdir -p "$log_dir"); then
    printf '%s\n' "Cannot create $log_dir. Check its permissions and available space, or set XDG_DATA_HOME to a writable directory." >&2
    exit 1
fi
if ! log=$(umask 077 && mktemp "$log_dir/setup-$(date +%Y%m%d-%H%M%S).XXXXXX"); then
    printf '%s\n' "Cannot create a setup log in $log_dir. Check permissions and available space." >&2
    exit 1
fi
status_file="$log.status"
trap 'rm -f "$status_file"' EXIT

(
    set -eu

    tmp=""
    stage="Check the platform"
    hint="Use a supported x64 or ARM64 macOS or Linux installation."
    finish() {
        code=$?
        trap - EXIT
        if [ "$code" -ne 0 ] && [ "$code" -ne 130 ] && [ "$code" -ne 143 ]; then
            printf 'Setup failed during %s (exit %s).\n%s\nLog: %s\n' "$stage" "$code" "$hint" "$log" >&2
        fi
        if [ -n "$tmp" ]; then
            rm -rf "$tmp" || printf 'Could not remove temporary setup directory %s.\n' "$tmp" >&2
        fi
        printf '%s\n' "$code" > "$status_file"
        exit "$code"
    }
    trap finish EXIT
    trap 'exit 130' INT
    trap 'exit 143' TERM
    step() {
        stage=$1
        hint=$2
        printf '\n%s\n' "$stage"
    }

    printf 'Foliotrace setup log: %s\n' "$log"

    fail() { printf '%s\n' "$*" >&2; exit 1; }
    have() { command -v "$1" >/dev/null 2>&1; }

    choose_parent() {
        if [ -n "${FOLIOTRACE_INSTALL_DIR:-}" ]; then
            printf '%s\n' "$FOLIOTRACE_INSTALL_DIR"
        elif [ "$node_os" = darwin ] && have osascript; then
            osascript -e 'POSIX path of (choose folder with prompt "Choose where to save Foliotrace")'
        elif [ -n "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ] && have zenity; then
            zenity --file-selection --directory --title="Choose where to save Foliotrace"
        elif [ -n "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ] && have kdialog; then
            kdialog --getexistingdirectory "$HOME" --title "Choose where to save Foliotrace"
        else
            printf 'Choose an existing folder for Foliotrace [%s]: ' "$HOME" >&2
            IFS= read -r choice || return 1
            printf '%s\n' "${choice:-$HOME}"
        fi
    }

    install_project() {
        step "Download the Foliotrace project" "Check that GitHub is reachable and the repository is public. For a private repository, download and extract the source ZIP while signed in, then run its launcher."
        parent=$(choose_parent) || fail "No installation folder was selected."
        [ -d "$parent" ] || fail "Choose an existing folder."
        parent=$(CDPATH= cd "$parent" && pwd -P)
        project="$parent/Foliotrace"
        [ ! -e "$project" ] && [ ! -L "$project" ] || fail "$project already exists. Run the launcher inside it or choose another folder."
        df -h "$parent"
        have curl || fail "Install curl or download and extract the project ZIP from GitHub."
        tmp=$(mktemp -d "$parent/.foliotrace-download.XXXXXXXX")
        archive=https://github.com/costinEEST/foliotrace/archive/refs/heads/main
        if have unzip; then
            curl -fLSs --retry 2 -o "$tmp/source.zip" "$archive.zip"
            unzip -q "$tmp/source.zip" -d "$tmp"
        elif have tar; then
            curl -fLSs --retry 2 -o "$tmp/source.tar.gz" "$archive.tar.gz"
            tar -xzf "$tmp/source.tar.gz" -C "$tmp"
        else
            fail "No supported archive tool found. Install unzip or tar, then retry."
        fi
        [ -f "$tmp/foliotrace-main/scripts/local.py" ] &&
            [ -f "$tmp/foliotrace-main/frontend/package.json" ] || fail "The download did not contain a complete Foliotrace project."
        mv "$tmp/foliotrace-main" "$project"
        rm -rf "$tmp"
        tmp=""
        CDPATH= cd "$project"
        printf 'Project installed in %s\n' "$project"
    }

    case "$(uname -s)" in
        Darwin) node_os=darwin ;;
        Linux) node_os=linux ;;
        MINGW*|MSYS*|CYGWIN*) fail "On native Windows, double-click LaunchFoliotrace.cmd." ;;
        *) fail "This installer supports macOS and Linux. See README.md for manual setup." ;;
    esac
    case "$(uname -m)" in
        x86_64|amd64) arch=x64 ;;
        arm64|aarch64) arch=arm64 ;;
        *) fail "This installer supports x64 and ARM64." ;;
    esac

    step "Locate the Foliotrace project" "Run setup from the full, extracted Foliotrace folder."
    launcher_dir=$(CDPATH= cd "$(dirname "$0")" && pwd -P)
    if [ -f "$launcher_dir/local.py" ] && [ -f "$launcher_dir/../frontend/package.json" ]; then
        CDPATH= cd "$launcher_dir/.."
    else
        install_project
    fi
    node_version=v26.13.1
    node_name="node-$node_version-$node_os-$arch"
    tools_dir="$data_dir/tools"
    export PATH="$tools_dir/bin:$tools_dir/$node_name/bin:$tools_dir/Ollama.app/Contents/Resources:$HOME/.local/bin:${PATH:-}:/usr/local/bin:/usr/bin:/bin"

    download() {
        have curl || fail "Install curl with your operating system's package manager, then run setup again."
        if [ -z "$tmp" ]; then
            mkdir -p "$tools_dir" || return 1
            tmp=$(mktemp -d "$tools_dir/.setup.XXXXXXXX") || return 1
        fi
        printf 'Downloading %s\n' "$1"
        curl -fLSs --retry 2 -o "$tmp/$2" "$1"
    }

    step "Check uv" "Check your internet connection and write access to $tools_dir, or install uv from https://docs.astral.sh/uv/getting-started/installation/."
    if ! have uv; then
        printf '%s\n' "Installing uv for this user."
        download https://astral.sh/uv/install.sh uv-install.sh
        UV_UNMANAGED_INSTALL="$tools_dir/bin" sh "$tmp/uv-install.sh"
    fi
    printf 'uv: %s\n' "$(command -v uv)"

    step "Check Node.js and npm" "Check the connection to nodejs.org and free space in $tools_dir. If setup cannot install Node.js, install Node.js 26 with npm and retry."
    node_major=0
    if have node; then
        if ! node_major=$(node -p 'process.versions.node.split(".")[0]'); then
            printf '%s\n' "The existing Node.js could not start. Setup will try a fresh Node.js download." >&2
            node_major=0
        fi
    fi
    if [ "$node_major" -lt 26 ] || ! have npm || ! have npx; then
        printf '%s\n' "Installing Node.js $node_version with npm for Foliotrace."
        archive="$node_name.tar.gz"
        release="https://nodejs.org/dist/$node_version"
        download "$release/$archive" "$archive"
        download "$release/SHASUMS256.txt" node-checksums
        step "Verify the Node.js download" "The archive or checksum may be incomplete. Rerun setup to download fresh copies."
        awk -v file="$archive" '$2 == file { print; found=1 } END { if (!found) exit 1 }' \
            "$tmp/node-checksums" > "$tmp/node-checksum"
        if have shasum; then
            (cd "$tmp" && shasum -a 256 -c node-checksum)
        else
            (cd "$tmp" && sha256sum -c node-checksum)
        fi
        step "Unpack Node.js" "Check available disk space and write access to $tools_dir."
        tar -xzf "$tmp/$archive" -C "$tmp"
        if [ ! -e "$tools_dir/$node_name" ]; then
            mv "$tmp/$node_name" "$tools_dir/"
        fi
    fi

    step "Check Ollama" "Check internet access and free disk space. On Linux, allow the installer to request administrator permission. To run without Ollama, retry with --no-ollama."
    manage_ollama=yes
    for arg do
        if [ "$arg" = "--no-ollama" ]; then manage_ollama=no; fi
    done

    if [ "$manage_ollama" = yes ] && ! have ollama; then
        if [ "$node_os" = darwin ]; then
            if [ -x /Applications/Ollama.app/Contents/Resources/ollama ]; then
                export PATH="/Applications/Ollama.app/Contents/Resources:$PATH"
            else
                printf '%s\n' "Installing Ollama for Foliotrace."
                if download https://ollama.com/download/Ollama-darwin.zip Ollama-darwin.zip &&
                    ditto -x -k "$tmp/Ollama-darwin.zip" "$tmp"; then
                    if [ ! -e "$tools_dir/Ollama.app" ]; then
                        mv "$tmp/Ollama.app" "$tools_dir/"
                    fi
                else
                    printf '%s\n' "Ollama installation failed. Foliotrace will still start." >&2
                fi
            fi
        else
            printf '%s\n' "Installing Ollama with its Linux installer. It may ask for administrator permission."
            if ! { download https://ollama.com/install.sh ollama-install.sh && sh "$tmp/ollama-install.sh"; }; then
                printf '%s\n' "Ollama installation failed. Foliotrace will still start." >&2
            fi
        fi
    fi

    step "Verify tool availability" "Install the missing tool or update PATH, then run setup again."
    have uv || fail "uv installation did not put uv on PATH."
    have npm && have npx || fail "Node.js installation did not provide npm and npx."
    if [ -n "$tmp" ] && rm -rf "$tmp"; then
        tmp=""
    fi
    step "Install project dependencies and start Foliotrace" "Read the error above. Check access to the package registries, disk space, and whether the localhost port is already in use. Try --port 8001 or --no-ollama if the error concerns that service."
    uv run --no-project --python 3.14 python scripts/local.py start --open-browser --check-model "$@"
) 2>&1 | tee -a "$log"
log_status=$?
if [ "$log_status" -ne 0 ]; then
    printf 'Could not write the complete setup log at %s. Check permissions and disk space.\n' "$log" >&2
    exit "$log_status"
fi
if [ ! -r "$status_file" ] || ! IFS= read -r status < "$status_file"; then
    printf 'Setup ended unexpectedly. See %s.\n' "$log" >&2
    exit 1
fi
exit "$status"
