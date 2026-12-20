# Git Friendly

**Your changes. Better commits.**

A small Bash command that turns staged changes into a proposed Conventional Commit
message using your existing AI CLI. Review, edit, or cancel before committing.

[Website & guide](https://asancheza.github.io/git-friendly/) ·
[Source](https://github.com/asancheza/git-friendly)

## Install

Requires Bash, Git, curl, and an authenticated
[Copilot CLI](https://github.com/github/copilot-cli) or
[Claude Code](https://code.claude.com/docs/en/overview).
Works with Bash 3.2 on macOS and Bash on Linux.

Inspect [install.sh](install.sh) before running downloaded code:

```sh
curl -fsSL https://raw.githubusercontent.com/asancheza/git-friendly/main/install.sh -o /tmp/install-git-friendly.sh
less /tmp/install-git-friendly.sh
sh /tmp/install-git-friendly.sh
```

The installer writes `~/.local/bin/git-friendly` and sets a global Git alias.
It updates an existing installation, but refuses to replace a different
`alias.friendly`. No sudo or shell configuration changes are needed.
Downloads are over HTTPS from `main`; there are no signed release artifacts
or installer-verified checksums.

## Use

```sh
git add path/to/file
git friendly
git friendly --provider claude
git friendly --preview
git friendly -h
```

1. Review the staged file summary and approve sending the diff to the AI provider.
2. Review the proposed English Conventional Commit message.
3. Choose `c` to commit, `e` to edit and commit, or Enter to cancel.

`--preview` generates the proposal without committing. Editing uses Git's configured
editor (`GIT_EDITOR`, `core.editor`, or your usual editor); deleting the entire
message aborts the commit. Normal Git hooks and signing settings apply.

## Guardrails and limits

- Only staged changes are included. Unstaged changes stay untouched.
- Never stages files, pushes, amends, or generates attribution trailers.
- Detects Copilot first, then Claude. Force a provider with `--provider`.
- Provider errors are visible; no silent fallback to another service.
- Requires an interactive terminal and checks for index or HEAD changes before commit.
- Rejects empty messages, malformed subjects, fences, control characters, and attribution.
- Rejects diffs over 60,000 bytes rather than silently truncating them.

**Cloud AI, not local inference.** The diff is sent to the selected provider only
after confirmation. Do not approve transmission of secrets or confidential code.
The AI provider's data handling policies and billing apply.
Copilot receives the prompt as a process argument, which may be visible to local
process-inspection tools.

AI tools are disabled, and generation runs from a private temporary directory
instead of the repository. Temporary input and message files are removed on exit;
the CLI may keep its own logs, settings hooks, or history. This is not an OS sandbox.
Installed CLI versions must support the flags used in `bin/git-friendly`.

## Develop

No runtime packages or build step:

```sh
bash -n bin/git-friendly
sh -n install.sh
python3 -m unittest discover -s tests -v
```

Tests use disposable repositories and mocked AI CLIs, with no cloud requests.
`docs/` is a dependency-free static website. GitHub Pages serves it from `main`.

## Uninstall

```sh
git config --global --unset alias.friendly
rm "$HOME/.local/bin/git-friendly"
```

## License

MIT. See [LICENSE](LICENSE).
