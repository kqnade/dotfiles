# AI client運用

Cursor CLIを標準で導入し、会社用Claude Codeは明示的に選択したマシンにだけ導入します。
認証情報とセッションは各clientが管理します。

## インストール

```sh
# Cursor CLIを含む標準構成
bash install.sh

# 会社用Claude Codeも導入
bash install.sh --with-work-claude
```

選択はchezmoiのローカル設定に保存します。通常の`mise run apply`でも保持されます。
既存マシンでは`chezmoi edit-config`で次のbooleanを設定し、`mise run apply`を実行しても有効化できます。

```toml
[data]
claude_work_enabled = true
```

未設定は`false`です。無効な型や環境変数の値はエラーになります。
macOS、Fedora、Arch Linuxと対応するWSLで同じ選択を使えます。

標準のtool pinは`mise.toml`、会社用Claude Codeのpinは`mise.work.toml`にあります。
取得情報はそれぞれ`mise.lock`と`mise.work.lock`に保持します。`apply`は有効な場合だけwork manifestをtrustし、
`mise -E work install --locked claude`で導入します。ホームのmise設定にも有効なtoolだけを配置します。
そのホーム設定は`lockfile = false`にし、`~/.config/mise/mise.lock`は配備しません。
Claudeの設定、hooks、Skillsのリンクも有効な場合だけ配備します。
ただし、既存の認可hookがある場合は、無効なマシンでもCursorとの互換性を保つためそのhookだけ更新します。

`claude_work_enabled = false`に戻すと配備・更新と管理wrapperからの起動を止めます。
インストール済みbinary、認証情報、セッション、既存のClaude設定は自動削除しません。

Cursor CLIは`cursor-agent`で起動します。初回は`cursor-agent login`で利用するaccountを確認してください。
Claudeのログインは承認済みの仕事用accountで行います。インストール自体はログインを実行しません。

## 指示と設定

| 対象 | 正本 |
|---|---|
| repository固有の制約・検証コマンド | 各repositoryの`AGENTS.md` |
| Claude固有の指示 | `CLAUDE.md`、`.claude/rules/` |
| Claudeの設定・保護 | `.chezmoitemplates/claude-settings.json.tmpl`、`dot_claude/` |
| 共通のuser instructions | `dot_agents/AGENTS.md` |
| 共通のworkflow Skills | `dot_agents/skills/` |
| 会社用Claudeの導入選択 | chezmoiローカル設定の`data.claude_work_enabled` |
| CursorのMCP server | `dot_cursor/modify_mcp.json` |

共通指示は`~/.agents/AGENTS.md`、Skillsは`~/.agents/skills/`に配備します。
Claudeには`~/.claude/CLAUDE.md`と`~/.claude/skills/<name>`からリンクします。
Cursorではrepositoryの`AGENTS.md`、利用可能なSkills、および `~/.cursor/rules/` へ配備する
薄い alwaysApply rule を使います。この rule は `$HOME` が workspace の祖先であるときだけ届きます。
`$HOME` 外の checkout では project の `.cursor/rules/` に同じ file を置きます。詳細は
[開発workflow](ai-workflows.md)です。Cursor IDE の Application Support settings.json は管理しません。

既存の`~/.claude/CLAUDE.md`がregular fileなら、適用前に内容を比較してください。
必要な指示を統合・保存するまで置換してはいけません。自動backupは行いません。

Claudeは`claude-md-and-agents-md`設定で`CLAUDE.md`と`AGENTS.md`を併せて読みます。
`AGENTS.override.md`だけに必須指示を置かず、許可された仕事用sessionの`/memory`で読み込み元を確認します。
automatic memoryは無効です。必要な引き継ぎは[開発workflow](ai-workflows.md)に従います。
macOSの設定modifierは管理hookを維持し、`tui`を保持します。管理外のhookは適用時に外れます。

## 会社用Claudeの利用範囲

Claudeのautomatic memoryは無効です。`claude`は`livesense-inc`と`jobtalk`以外のdirectoryでも起動します。
設定とセッションは`~/.claude`にあり、wrapperは仕事用のGitHub tokenを渡します。
hookは入力の`cwd`が絶対pathであることを確認し、repositoryのownerでは拒否しません。
会社のrepositoryでは承認済みの仕事用accountを使います。会社の内容を個人用accountや未承認のサービスに渡してはいけません。

Cursorは既定でClaudeのuser hooksも読み込みます。repository hookは、Cursorのversion情報を持つ
`preToolUse`と`beforeSubmitPrompt`をClaudeのイベントと区別します。
Cursorの利用accountとデータの扱いは、そのrepositoryの規約に従ってください。

LinuxのHerdr integrationは会社用Claudeが有効な場合だけ導入します。

## Web検索（Parallel、Exa）

Claude CodeとCursorはParallelとExaのhosted MCPでweb検索します。検索クエリと取得するURLは各社へ送られます。
会社のrepositoryで使う場合も同じです。サインイン後の呼び出しは各社のaccountに課金されます。
使い分けは共通指示`dot_agents/AGENTS.md`の`Web search`と、Cursorの`dot_cursor/rules/agents.mdc`に書きます。

- Claude CodeはParallelを設定の`extraKnownMarketplaces`で`parallel-web/parallel-agent-skills`から登録し、
  `parallel@parallel-agent-skills`を有効にします。Exaは`exa@claude-plugins-official`を有効にします。
  未取得のpluginはsession開始後に背景で取得されます。`/plugin`のErrorsに`not cached`が出る場合は、
  `claude plugin install exa@claude-plugins-official`のように対象を指定してインストールします。
- Claude Codeの両pluginはサインインなしでも検索できます。Parallelの`web_research`とExa Agentはサインインが必要で、
  `/mcp`で`parallel-search`または`exa`を選んでサインインします。
- Parallel pluginのdeep research、enrichment、FindAll、Monitorのskillは`parallel-cli`の導入と認証が別に必要です。
  このrepositoryは`parallel-cli`を導入しません。
- Cursorは`~/.cursor/mcp.json`の`mcpServers.parallel`と`mcpServers.exa`に、サインインを要求する
  `https://mcp.parallel.ai/mcp?login`と`https://mcp.exa.ai/mcp?login`を設定します。ほかのserverとキーは保持します。
  既存ファイルのコメントと末尾カンマは読み込めますが、書き戻すとコメントは消えます。
  初回はCursorのMCP設定、または`cursor-agent mcp login parallel`と`cursor-agent mcp login exa`でサインインします。

## New Relic への telemetry

ローカルの OpenTelemetry Collector（`127.0.0.1:4318`）が T3 Code と Claude Code の telemetry を OTLP/HTTP で受け取り、
マスクした結果を既存の New Relic（`https://otlp.nr-data.net`）へ転送します。
macOS では LaunchAgent `dev.mise.otelcol`、Linux と WSL では systemd user unit として常駐します。
設定は `dot_config/otelcol/config.yaml`、起動処理は `scripts/otelcol-serve.sh` にあります。

- 転送するのは `service.name` が `claude-code`、`t3code-desktop`、`t3code-server`、`t3code-web` のものだけです。
  Claude Code は OTLP の環境変数を実行するコマンドにも引き継ぐため、それ以外のプロセスの telemetry は破棄します。
- `user.email`、`user.account_uuid`、`user.account_id`、`user.id`、`user.name`、`enduser.id`、`process.owner`、
  `organization.id`、`db.query.text`、`exception.stacktrace` を削除します。
- `git.cwd`、`checkpoint.cwd`、`checkpoint.from_ref`、`checkpoint.to_ref`、`url.full`、`url.path` は値全体を
  `sha256:<hex>` に置き換えます。個人と仕事を区別しません。
- それ以外の文字列でも、ホーム配下のパス（`/Users/…`、`/home/…`、`C:\Users\…`）、T3 Code の worktree
  （`.t3/worktrees/…`）、`github.com/<owner>/<repo>…`、`livesense-inc/…`・`jobtalk/…`（大文字小文字、`\`、`%2F` の区切りを含む）を
  一致した部分ごとに `sha256:<hex>` へ置き換えます。
- 置き換えは resource・span・span event・datapoint・log の属性値、span の status message、ログ本文に適用します。
  リストとマップの属性値は `git.args.0` のようなキーへ展開し、リストとマップのログ本文は文字列にしてから適用します。
  span 名、event 名、scope、metric の説明、span link の属性は対象外です。パスに空白があると、空白より後ろは置き換わりません。
- `host.name`、コマンド名、`http.route` などはそのまま送ります。saltは使わないため、
  同じ値は同じハッシュになって集計できる一方、元の値を知っていれば照合できます。
- Claude Code は `CLAUDE_CODE_ENABLE_TELEMETRY=1` で metrics と logs を送ります。
  プロンプト本文やツール引数を記録する `OTEL_LOG_*` は有効にしません。
- T3 Code は macOS だけで、`~/.t3/userdata/settings.json` の `observability` に送信先を書きます。
  T3 Code は送信先を起動時に読むため、適用後に再起動してください。

New Relic のライセンスキーは、Collector の起動時に `client_runtime.onepassword.references.new_relic` を
1Password から読み、Collector の環境変数だけに渡します。読めない間は 10 秒間隔で最大 6 回試し、
それでも読めなければ終了して launchd または systemd の再起動に任せます。
WSL では `~/.local/bin/op` の proxy が Windows 側の `op.exe` を起動します。systemd user unit には
Windows の PATH と interop の環境変数が渡らないため、起動できずに再試行を続ける場合があります。
ログは macOS が `~/Library/Logs/otelcol.err`、Linux が `journalctl --user -u dev.mise.otelcol` です。
`mise run doctor` はサービスの登録だけを確認し、New Relic への到達は確認しません。

```sh
mise exec -- python3 -B scripts/ci/test-otelcol-masking.py
mise exec -- python3 -B scripts/ci/test-otelcol-serve.py
mise exec -- python3 -B scripts/ci/test-t3-settings.py
```

## 管理ファイルの削除と検証

適用時は`.chezmoiremove`に列挙した廃止済みの管理ファイルだけを削除します。
書くのは、過去に管理していた個別ファイルか管理symlinkだけです。ディレクトリを書くと、その中の未管理ファイルまで再帰削除されます。
認証情報、セッション、一覧にない独自のSkillsや設定、インストール済みpackageは削除しません。
一覧にある設定ファイルは追加したキーも含めて削除するため、必要な内容は適用前に保存してください。
退役エントリは、追加後に全マシンで`mise run apply`が一度通るまで残します。収束したらエントリを外します。外すまで、同じパスへ後から置いたファイルもapplyのたびに消えます。
退役クライアントの標準設定（`.pi/agent/settings.json`、`.codex/config.toml`、`.config/opencode/opencode.json`）は、手動で使い直した設定と衝突するため、収束後は先に外します。
廃止したCodex使用量exporterとDSH用Ollamaの管理サービスは、停止してから定義を削除します。
停止に失敗した場合は適用を失敗させます。モデルデータは削除しません。

```sh
mise exec -- python3 -B scripts/ci/test-ai-clients.py
mise exec -- python3 -B scripts/ci/test-claude-settings.py
mise exec -- python3 -B scripts/ci/validate-claude-authorization.py
mise exec -- python3 -B scripts/ci/test-chezmoi-remove.py
mise exec -- python3 -B scripts/ci/test-client-workflow-reset.py
mise exec -- python3 -B scripts/ci/validate-repository.py
chezmoi diff
```

テストは一時directoryとstub CLIを使い、会社のrepositoryや認証情報を読みません。
完全な配備には`mise run apply`を使い、適用後は新しいshellとclient sessionで確認します。
配置のテストだけでは、実sessionの読み込みやaccountの確認を保証しません。

## 参照

- [Claude instructions / AGENTS.md](https://code.claude.com/docs/en/memory#agents-md)
- [Cursor CLI](https://cursor.com/docs/cli/overview)
- [CursorのClaude hooks互換機能](https://cursor.com/docs/reference/third-party-hooks)
- [Cursor hooksの入力形式](https://cursor.com/docs/hooks)
