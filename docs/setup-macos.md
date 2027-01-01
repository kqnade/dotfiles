# macOS セットアップ

Apple Silicon を対象にします。Intel macOS は対象外です。OS 標準の zsh、Git、OpenSSH と
Xcode Command Line Tools を利用します。

## 初回セットアップ

```bash
curl -fsSL https://raw.githubusercontent.com/kqnade/dotfiles/trunk/install.sh | bash
```

Command Line Tools が未導入の場合は OS の確認画面が開きます。完了後、
`install.sh` が mise の導入、repository checkout、`mise bootstrap --yes` まで
続行します。

## system packages

[mise/config.toml](../mise/config.toml) の `[bootstrap.packages]` が次を管理します。

- sheldon の aqua バイナリが参照する `openssl@4`（mise の `brew` manager）
- Cask の Cursor / Grok Build（`grok-build-app`）、T3 Code（`t3-code`）、Scroll Reverser

`cursor-agent` は pinned mise tool のままにし、`brew-cask:cursor-cli` は入れません。
aqua / mise tool で完結する CLI は brew formula に寄せません。formula はランタイム共有
ライブラリなど、それ以外で埋められない最小分だけにします。

## macOS defaults

Dock、Finder、keyboard、trackpad は mise の friendly sections、それ以外は
`[bootstrap.settings.macos.defaults]` で宣言します。

次の imperative 処理だけを idempotent hook に残しています。

- TextEdit を一度起動し、sandboxed defaults 用の container を作る
- Finder plist の icon arrange 設定
- screenshot directory の作成と設定
- `~/Library` の hidden flag 解除
- Dock、Finder、SystemUIServer の再起動

## SKK

yaskkserv2 は Cargo Git backend から build し、mise が
`~/Library/LaunchAgents/dev.mise.yaskkserv2.plist` を管理します。

```bash
launchctl print "gui/$(id -u)/dev.mise.yaskkserv2"
```

server は `127.0.0.1:1178` を listen します。macSKK から同じ endpoint を指定すれば、
Neovim の skkeleton と辞書 server を共有できます。
