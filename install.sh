#!/bin/sh
set -eu

for tool in git bash curl; do
    command -v "$tool" >/dev/null 2>&1 || {
        printf 'git-friendly: required command not found: %s\n' "$tool" >&2
        exit 1
    }
done

target="$HOME/.local/bin/git-friendly"
alias_value="!\"$target\""
existing=$(git config --global --get alias.friendly || :)
if [ -n "$existing" ] && [ "$existing" != "$alias_value" ]; then
    printf 'git-friendly: alias.friendly already exists; refusing to overwrite it.\n' >&2
    exit 1
fi
mkdir -p "$HOME/.local/bin"
umask 077
download=$(mktemp "$HOME/.local/bin/.git-friendly.XXXXXXXX")
trap 'rm -f "$download"' EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
curl --fail --silent --show-error --location --proto '=https' --tlsv1.2 \
    https://raw.githubusercontent.com/asancheza/git-friendly/main/bin/git-friendly \
    -o "$download"
bash -n "$download"
chmod 755 "$download"
mv "$download" "$target"
git config --global alias.friendly "$alias_value"
printf 'Installed %s\nRun git friendly -h for help.\n' "$target"
