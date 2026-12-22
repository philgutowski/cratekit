#!/bin/sh
# SessionStart hook: in a cloud container, build the venv once and say what was
# found; locally, list the attended cards. Stdout reaches the model as context.
cd "${CLAUDE_PROJECT_DIR:-$(pwd)}" || exit 0

# Locally: never fails the session start.
if [ -z "$CLAUDE_CODE_REMOTE" ]; then
    if [ -x .venv/bin/python ]; then
        out=$(timeout 20 .venv/bin/python scripts/board.py local 2>/dev/null) && {
            printf '%s\n' "Cratekit local work, from the board's attended cards:"
            printf '%s\n' "$out"
            printf '%s\n' "Offer Phillip the first ready card; each card's body says what to run and when it is done, and the attended work section of docs/METHOD-local.md says how to branch and commit it without colliding with the cloud."
        }
    fi
    exit 0
fi

note() { printf '%s\n' "$*"; }

if [ ! -x .venv/bin/python ]; then
    if command -v uv >/dev/null 2>&1; then
        uv venv --python 3.12 .venv >/dev/null 2>&1 \
            && uv pip install --python .venv/bin/python -e '.[dev]' >/dev/null 2>&1
    else
        python3.12 -m venv .venv >/dev/null 2>&1 \
            && .venv/bin/pip install -q -e '.[dev]' >/dev/null 2>&1
    fi
fi

# A real rclone for the backup and restore tests (U1176): the distribution's package,
# downloaded and extracted into an ignored folder in the checkout, never installed, and
# put first on PATH through CLAUDE_ENV_FILE. Every step is bounded; none fails the start.
RCLONE_DIR=.cloud-rclone
STEP=${CRATEKIT_FETCH_TIMEOUT:-120}
LISTS=${CRATEKIT_APT_LISTS:-/var/lib/apt/lists}

no_rclone() {
    note "rclone could not be fetched: $*. The backup and restore tests fail here, and cloud_battery.py compare refuses a baseline measured with rclone; the docs/solutions entry on rclone says how to fetch it by hand."
}

fetch_rclone() {
    command -v apt-get >/dev/null 2>&1 || { no_rclone "apt-get is not on PATH"; return 1; }
    command -v dpkg >/dev/null 2>&1 || { no_rclone "dpkg is not on PATH"; return 1; }
    if ! ls "$LISTS" 2>/dev/null | grep -q '_Packages'; then
        timeout -k 5 "$STEP" apt-get update -qq >/dev/null 2>&1 \
            || { no_rclone "refreshing the package lists failed or took over ${STEP}s"; return 1; }
    fi
    rm -rf "$RCLONE_DIR" && mkdir -p "$RCLONE_DIR/deb" \
        || { no_rclone "$RCLONE_DIR could not be made"; return 1; }
    (cd "$RCLONE_DIR/deb" && timeout -k 5 "$STEP" apt-get download -qq rclone >/dev/null 2>&1) \
        || { no_rclone "apt-get download rclone failed or took over ${STEP}s"; return 1; }
    for deb in "$RCLONE_DIR"/deb/rclone_*.deb; do
        [ -f "$deb" ] || { no_rclone "apt-get download left no rclone package"; return 1; }
        timeout -k 5 "$STEP" dpkg -x "$deb" "$RCLONE_DIR" >/dev/null 2>&1 \
            || { no_rclone "dpkg -x could not extract $deb"; return 1; }
    done
}

rclone_version() {
    (timeout -k 5 20 "$1" version 2>/dev/null | head -n 1) 2>/dev/null
}

rclone_step() {
    bin="$(pwd -P)/$RCLONE_DIR/usr/bin"
    if [ ! -x "$bin/rclone" ]; then
        if command -v rclone >/dev/null 2>&1; then
            note "rclone: $(rclone_version rclone) was already on PATH."
            return 0
        fi
        fetch_rclone || return 0
        [ -x "$bin/rclone" ] || { no_rclone "the package held no usr/bin/rclone"; return 0; }
    fi
    version=$(rclone_version "$bin/rclone")
    case "$version" in
        rclone\ v*) ;;
        *)
            # A folder left broken, say by a start cut short in dpkg -x, is fetched once more.
            fetch_rclone || return 0
            version=$(rclone_version "$bin/rclone")
            ;;
    esac
    case "$version" in
        rclone\ v*) ;;
        *) no_rclone "$RCLONE_DIR/usr/bin/rclone did not say its version"; return 0 ;;
    esac
    if [ -z "$CLAUDE_ENV_FILE" ]; then
        no_rclone "the hook was given no CLAUDE_ENV_FILE to put it on PATH"
        return 0
    fi
    printf 'export PATH="%s:$PATH"\n' "$bin" >>"$CLAUDE_ENV_FILE" \
        || { no_rclone "CLAUDE_ENV_FILE could not be written"; return 0; }
    note "rclone: $version put first on PATH from $RCLONE_DIR/usr/bin."
}

rclone_step

if .venv/bin/python -c 'import cratekit, pytest, xdist' >/dev/null 2>&1; then
    note "Cratekit cloud session: .venv is built with the dev extras; run every tool through .venv/bin/."
else
    note "Cratekit cloud session: .venv could not be built by the session hook. Build it by hand: uv venv --python 3.12 .venv && uv pip install --python .venv/bin/python -e '.[dev]'."
fi
note "This is a cloud container, where Cratekit is built: the cloud-unit skill is the pipeline and scripts/board.py cloud the queue. GitHub GraphQL is refused here, so gh issue, gh repo and gh project fail; gh api on repos/... REST paths works. The Linux suite carries about 31 machine bound failures with rclone on PATH; scripts/cloud_battery.py tells yours from the machine's, and scripts/mutate.py --known-failures subtracts them, each refusing a baseline measured with another rclone."
exit 0
