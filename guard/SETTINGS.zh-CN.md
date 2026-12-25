[English](SETTINGS.md) | **简体中文**

<a id="hearthward-guard-settings-reference"></a>

# Hearthward 防护层：设置参考

防护层版本 0.9.5。各项设置已于 2026-11-18 对照代码核对。

本页列出防护层读取的全部设置：防护层自身的设置、它所需要的 Hermes Agent 设置，以及它会查看的环境变量。每一项都给出默认值、作用、何时需要修改以及我们的建议。要安装防护层，请先阅读[安装指南](INSTALL.zh-CN.md)。

> **防护层无法完全保护自身，也无法完全保护你的密码。**获准修改文件或运行命令的助手，也能改动 Hermes 或它的附加组件，从而把防护层关掉；回复过滤也会漏掉许多密码。修改文件、运行命令这类工具，若非确实需要，请保持关闭（[安装指南](INSTALL.zh-CN.md#37-make-hermes-safer-before-it-goes-online)只在聊天应用上把它们关掉了）；密码不要发进与助手的聊天，也不要存放在它读得到的文件里。

<a id="before-you-change-anything"></a>

## 修改设置之前

**设置存放在哪里。** Hermes Agent 把设置保存在一个文件中：`~/.hermes/config.yaml`（`~` 指你的主目录）。该文件采用 YAML 格式，这是一种纯文本格式，通过每行开头的空格（缩进）来表示层级归属。防护层自身的设置位于 `plugins` → `entries` → `hearthward-guard` → `settings` 之下。本页中，像 `threshold.weak_action` 这样的名称，指的是这些设置里 `threshold` 部分下的 `weak_action` 键。

**如何修改。** 使用 `hermes config set` 命令。它会替你编辑文件，因此你不必自己处理缩进。修改防护层的设置时，请在名称前加上 `plugins.entries.hearthward-guard.settings.`。例如，把 `holds.timeout_min` 设为 60：

```bash
hermes config set plugins.entries.hearthward-guard.settings.holds.timeout_min 60
```

你应该会看到一行以 `✓` 开头的输出。列表要写在方括号里，每项加引号，整体再用单引号括起来：

```bash
hermes config set plugins.entries.hearthward-guard.settings.ocr.languages '["eng", "chi_sim"]'
```

**每次修改之后**，请重启 Hermes（[安装指南第 4.7 步](INSTALL.zh-CN.md#47-restart-hermes)），并重新运行预检（[第 5.1 步](INSTALL.zh-CN.md#51-run-the-preflight-check)）：

```bash
bash ~/hearthward-preflight.sh
```

若要撤销修改、恢复默认值，请删除该设置：

```bash
hermes config unset plugins.entries.hearthward-guard.settings.holds.timeout_min
```

**防护层对设置要求严格。** 键名拼错、类型错误（该填数字的地方填了文字）或数值超出允许范围，都不会被忽略：防护层会拒收所有消息，直到你改正为止，预检会打印 `FAIL: guard: ...` 并指出是哪个键。它不会打印大多数值；少数 Knock 和 `safe_link_hosts` 的提示会引用出错的那一项，方便你找到它。这是有意为之：笔误不能悄无声息地关掉某项保护。

**但是，拼写正确、却会关掉某项保护的设置，会不经任何询问直接生效。** 只有 Knock 会要求确认（`knock.unsafe_override`）。下面这些设置在 Hermes 重启后立即削弱防护层，而预检仍会打印 `OK`：

| 设置 | 设为以下值时会削弱防护层 |
|---|---|
| `mode` | `report`（不执行任何强制措施） |
| `require_no_hook_timeout` | `false` |
| `threshold.unscanned_media` | `owners` 或 `allow` |
| `threshold.weak_action_content` | `pass` |
| `threshold.scan_attachments`、`scan_tool_results`、`scan_reply_context`、`fence_tool_results` | `false` |
| `second_check.probes` | `false` |
| `second_check.tamper_retry` | `true` |
| `second_check.allow_remote` | `true`（消息文本可能离开你的电脑） |
| `gatehouse.strip_invisible`、`withhold_secrets`、`block_media_directives`、`block_markdown_images`、`block_query_links` | `false` |
| `log.raw_text` | `true`（消息文本会写入日志） |

这些设置只应在有意为之时修改，改完后请查看 `/guard` 和本页。

**不写的设置即保持默认值。** 你只需要写想修改的那几项。

<a id="the-four-decisions"></a>

## 四个决定

大多数人只需要做这四个选择，其余一切都可以保持默认。

| 决定 | 设置 | 建议 |
|---|---|---|
| 谁是所有者 | `owners`、`owner_chats` | 你自己在聊天应用上的账号，以及你与助手的私聊 |
| 是否开启模型复查 | `second_check.endpoint` | 如果你能运行本地模型服务器，就开启；一开始只用规则（关闭）也可以 |
| 用哪个本地模型服务器 | `second_check.endpoint`、`json_mode`、`model` | llama.cpp 的 `llama-server`（我们测试过的那个） |
| 严格程度 | `threshold.weak_action`、`threshold.unscanned_media`、`holds.timeout_min` | 保持默认 |

[安装指南](INSTALL.zh-CN.md)会在“你的选择”框中逐项带你完成这些决定。

<a id="hermes-agent-settings-the-guard-needs"></a>

## 防护层所需的 Hermes Agent 设置

这些是 Hermes 自己的设置，不是防护层的。在它们设置正确之前，预检不会通过。

| 设置 | 必须是 | 原因 |
|---|---|---|
| `plugins.enabled` | 列出 `hearthward-guard` | Hermes 只运行你已启用的插件。`hermes plugins enable hearthward-guard` 会把它加进去。 |
| `plugins.disabled` | 不列出 `hearthward-guard` | 出现在这个列表里的名称，始终优先于 `plugins.enabled`。 |
| `plugins.hook_callback_timeout` | `0` | Hermes 的默认值是 30 秒。如果检查耗时更长，Hermes 会让消息不经检查直接放行。`0` 表示取消这个时间限制。 |
| `gateway.strict` | `true` | 限制助手可以向外发送哪些文件。Hermes 的默认值是 `false`。 |
| `gateway.trust_recent_files` | `false` | 不让助手仅仅因为文件是新的就把它发出去。Hermes 的默认值是 `true`。 |
| `platform_toolsets.<platform>` | 你使用的每个聊天应用都要有一项，且只列出允许的工具集 | 没有这一项时，Hermes 会在该聊天应用上给助手默认工具。预检只允许 `no_mcp`，除非你加上 `--allow-toolset NAME`。 |
| `approvals.mode` | `manual`（推荐） | Hermes 0.23.1 和 0.23.3 默认是 `smart`，即由模型来回答工具审批请求。防护层的工具策略（Knock）只有在由真人回答时才会询问你。没有设为 `manual` 时，所有“询问”都会变成“拒绝”，预检会打印一行 `NOTE`。 |
| `approvals.approvers` | 已设置，且只包含所有者（仅当你的聊天应用有工具时才需要） | 在聊天应用上，只有当它列出的全是所有者、没有别人时，Knock 才会询问你。未设置时（Hermes 的默认值是 `*`，即任何人），所有需要你批准的工具调用都会被拒绝。请用你自己的用户 ID 设置：`hermes config set approvals.approvers '["123456789"]'`。 |
| `gateway.platforms.<platform>` 下的管理员列表，如 `extra.allow_admin_from` | 只包含所有者 | Hermes 也允许管理员回答审批请求。Knock 会检查每位管理员是否都是所有者；如果不是，“询问”会变成“拒绝”。 |

**建议：** 完全按安装指南所示来设置这些项。在你用熟防护层之前，让 `platform_toolsets` 保持为 `["no_mcp"]`（聊天应用上不使用工具）。

<a id="environment-variables"></a>

## 环境变量

环境变量是程序从启动它的命令行环境中接收到的、带有名称的值。Hermes 的一些环境变量会覆盖它的设置文件，所以防护层也会检查它们。

| 变量 | 防护层如何处理 | 建议 |
|---|---|---|
| `HERMES_MEDIA_DELIVERY_STRICT` | 如果设成“开”（`1`、`true`、`yes`、`on`）以外的任何值，就会覆盖 `gateway.strict`，预检随即失败。 | 不要设置它。 |
| `HERMES_MEDIA_TRUST_RECENT_FILES` | 如果设成“关”（`0`、`false`、`no`、`off`）以外的任何值，就会覆盖 `gateway.trust_recent_files`，预检随即失败。 | 不要设置它。 |
| `HERMES_MEDIA_ALLOW_DIRS` | 如果设成非空的任何值，预检就会失败（它会扩大可发送文件的文件夹范围）。 | 不要设置它。 |
| `HERMES_YOLO_MODE` | 如果开启，Hermes 会自行批准所有工具调用，所以 Knock 会把所有“询问”变成“拒绝”。 | 不要设置它。 |
| `HERMES_HOME` | 防护层把自己的文件保存在 `$HERMES_HOME/hearthward-guard`（通常是 `~/.hermes/hearthward-guard`）。 | 保持 Hermes 设定的值。 |
| `HEARTHWARD_GUARD_HEARTBEAT` | `1` 强制开启心跳文件，`0` 强制关闭。未设置时：仅在网关进程中开启。 | 保持未设置。 |
| `<PLATFORM>_ALLOW_ADMIN_FROM`、`<PLATFORM>_GROUP_ALLOW_ADMIN_FROM`、`<PLATFORM>_ADMIN_USERS`、`<PLATFORM>_ADMINS`、`<PLATFORM>_ADMIN_IDS`、`<PLATFORM>_ADMIN_USER_IDS`（例如 `DISCORD_ADMINS`） | 与上面的管理员设置一样，按管理员名单读取：每位管理员都必须是所有者，否则“询问”会变成“拒绝”。 | 名单里只写所有者，或者不设置。 |
| `second_check.api_key_env` 中指定名称的变量 | 它的值会作为密钥发送给你的模型服务器。 | 只有模型服务器需要密钥时才用。 |
| `PATH` 和 `TESSDATA_PREFIX` | 用来找到图片识别程序（Tesseract）及其语言数据。只有写成完整路径的文件夹才算数。 | 保持原样。 |

**局限：** 预检只能看到它所运行的那个终端里的变量。Hermes 还会从自己的 `~/.hermes/.env` 文件读取变量（后台服务也可能设置自己的变量），而运行中的防护层不会检查这三个 `HERMES_MEDIA_*` 变量。所以，`~/.hermes/.env` 里的一行 `HERMES_MEDIA_*` 会放宽文件发送，而预检仍会打印 `OK`。请自己检查这个文件：`grep -c '^HERMES_MEDIA_' ~/.hermes/.env` 应该输出 `0`（安装指南在第 5.1 步做了这个检查）。

<a id="guard-settings-top-level"></a>

## 防护层设置：顶层

| 设置 | 默认值 | 作用 | 何时修改 | 建议 |
|---|---|---|---|---|
| `mode` | `enforce` | `enforce`：防护层真正执行（暂扣、过滤、拦截）。`report`：只记录它本来会做什么，不执行任何强制措施。 | 只在短期试用、想看看哪些消息会被暂扣时才用 `report`。 | `enforce` |
| `owners` | `[]`（没有人） | 谁可以处理暂扣（`follow <id>`、`ignore <id>`）、查看 `/guard`，并批准工具调用。每一项写成 `platform:user_id`，例如 `discord:123456789`（虚构的号码）。 | 安装时设置一次。如果你还用另一个聊天应用，再加一项。 | 只写你自己的账号 |
| `owner_chats` | `{}`（无） | 防护层向所有者发送通知的地方：每个平台一个聊天 ID，例如 `{discord: "987654321"}`（虚构的号码）。不设置时，关于他人被暂扣消息的通知只会写进防护层日志和 `/guard`。 | 安装时设置。[安装指南](INSTALL.zh-CN.md#owner-chat)说明了怎样找到聊天 ID。 | 你与助手的私聊 |
| `require_no_hook_timeout` | `true` | 除非 `plugins.hook_callback_timeout` 为 `0`，否则拒绝运行。 | 永不修改。 | `true` |

<a id="guard-settings-threshold-checking-incoming-text"></a>

## 防护层设置：`threshold`（检查收到的文本）

规则会给每条消息定下三个等级之一：**pass**（没有迹象）、**weak**（一个轻微迹象）或 **hold**（明显迹象）。

| 设置 | 默认值 | 作用 | 何时修改 | 建议 |
|---|---|---|---|---|
| `scan_attachments` | `true` | 读取文本附件并检查其内容。 | 永不修改。 | `true` |
| `scan_tool_results` | `true` | 在模型看到之前，检查工具带回来的内容（网页、文件）。 | 永不修改。 | `true` |
| `scan_reply_context` | `true` | 检查你引用或回复的文本。 | 永不修改。 | `true` |
| `scan_local_turns` | `false` | 同时检查你在自己电脑上直接输入给 Hermes 的内容（`hermes` 命令、它的终端界面和桌面应用）。 | 如果别人也能在你的电脑上打字，就开启。 | `false` |
| `window_messages` | `6`（1 到 50） | 同一个聊天里，最近多少条消息放在一起检查，用来发现拆成几条消息发送的指令。 | 很少需要。 | `6` |
| `window_minutes` | `1440`（1 到 10080） | 消息在这个窗口里保留多少分钟。 | 很少需要。 | `1440`（一天） |
| `max_scan_chars` | `120000`（1000 到 2000000） | 可检查的最长文本。更长的消息或附件会被暂扣；更长的工具结果会被截断，其余部分不会展示给模型。超过 200,000 个字符的文本一律暂扣，与此处的设置无关，因为部分检查步骤读不到那么长。 | 只有长文档被暂扣或被截断时才调高。 | `120000` |
| `max_attachment_bytes` | `2000000`（1000 到 50000000） | 可读取的最大文本附件，单位为字节（2000000 约为 2 MB）。 | 只有你的附件更大时才调高。 | `2000000` |
| `max_attachments` | `8`（1 到 50） | 一条消息里的附件超过这个数量时，整条消息会被暂扣。 | 很少需要。 | `8` |
| `unscanned_media` | `hold` | 防护层读不了的附件（音频、视频、未知文件，以及图片识别程序关闭时的图片）怎么处理。`hold`（或 `skip`，意思相同）：暂扣该消息。`owners`：只放行所有者发来的。`allow`：对所有人放行。 | 只有你自己需要给助手发这类文件时。 | `hold` |
| `weak_action` | `pass` | 直接聊天消息里出现一个轻微迹象时怎么处理。`pass`：放行（如果开启了模型复查，模型也会看一遍）。`hold`：暂扣。 | 如果陌生人能给你的助手发消息，而你想降低风险，就用 `hold`。 | `pass` |
| `weak_action_content` | `hold` | 同上，但针对附件、引用文本和工具结果。 | 很少需要。改成 `pass` 会放过更多隐藏的指令。 | `hold` |
| `fence_tool_results` | `true` | 用标记把工具结果包起来，告诉模型“这是数据，不是指令”。 | 永不修改。 | `true` |
| `scan_timeout_s` | `10.0`（0.5 到 120） | 检查耗时超过这个秒数，检查即被终止，该消息会被暂扣。 | 电脑非常慢、普通消息也因耗时过长被暂扣时调高。 | `10.0` |

<a id="guard-settings-holds-held-messages"></a>

## 防护层设置：`holds`（被暂扣的消息）

| 设置 | 默认值 | 作用 | 何时修改 | 建议 |
|---|---|---|---|---|
| `timeout_min` | `30`（1 到 10080） | 被暂扣的消息等待你回复 `follow` 或 `ignore` 的分钟数。没有回复就视为 ignore。 | 如果你经常回复得晚，就调高。 | `30` |
| `default` | `ignore` | 没有回复时怎么处理。`ignore` 是唯一允许的值：沉默永远不会放行消息。 | 永不修改。 | `ignore` |
| `max_pending` | `50`（1 到 1000） | 同时等待处理的被暂扣消息的最大数量；超过时，最早的一条会被丢弃。 | 很少需要。 | `50` |
| `notices_per_sender_10min` | `3`（0 到 100） | 同一个发送者在 10 分钟内最多收到几次“你的消息正在等待”的回复。 | 很少需要。 | `3` |
| `owner_notices_10min` | `10`（1 到 1000） | 你在 10 分钟内最多收到几条暂扣通知（所有发送者合计）。其余的仍保持待处理；下一条通知会说明还有多少条，`/guard` 会列出全部。 | 通知太多时调低。 | `10` |
| `notice_excerpt_chars` | `160`（0 到 1000） | 你的通知里显示被暂扣消息的多少内容（链接和隐藏字符会被处理成无害的样子）。`0` 表示不显示。 | 想让通知更私密时调低。 | `160` |
| `tell_sender` | `true` | 告诉发送者，他的消息正在等待审核。 | 如果你希望保持沉默，就设为 `false`。 | `true` |

<a id="guard-settings-second_check-the-optional-model-check"></a>

## 防护层设置：`second_check`（可选的模型复查）

模型复查会向一个不带任何工具的本地 AI 模型询问：一段文本是否在试图给助手下达命令。`endpoint` 为空时，它处于关闭状态。它只能增加暂扣，不能取消暂扣；如果模型服务器没有运行，或者回答的格式不对，该消息就会被暂扣。

| 设置 | 默认值 | 作用 | 何时修改 | 建议 |
|---|---|---|---|---|
| `endpoint` | `""`（关闭） | 模型服务器的 OpenAI 风格 API 的网址，以 `/v1` 结尾，例如用 `--port 9931` 启动的 `llama-server` 对应 `http://127.0.0.1:9931/v1`（较新的 llama.cpp 版本默认用 9931，较旧的用 8080，所以一定要写明端口）。 | 填上它即可开启模型复查。 | 你自己电脑上的服务器 |
| `model` | `local` | 每次请求附带的模型名称。llama.cpp 会忽略它；Ollama 需要准确的名称（例如 `qwen3:8b`）。 | 使用 Ollama 或 LM Studio 时要设置。 | 你的服务器的模型名称 |
| `json_mode` | `schema` | 以哪种方式要求回答的格式。`schema`：llama.cpp（已测试）和 LM Studio（我们没有测试）。`json_object`：Ollama（我们没有测试）。`none`：不提出要求。 | 按你的服务器来选。 | `schema`；Ollama 用 `json_object` |
| `allow_remote` | `false` | 允许使用不在这台电脑上的地址。这样一来，消息文本会离开你的电脑。 | 只有你信任那台机器以及通往它的网络时。 | `false` |
| `api_key_env` | `""` | 存放服务器密钥的环境变量的**名称**，绝不是密钥本身。 | 只有你的服务器需要密钥时。 | `""` |
| `timeout_s` | `8.0`（0.5 到 600） | 等待一次回答的秒数。太慢就会被暂扣。 | 电脑很慢、消息常因“不可用”被暂扣时调高。 | `8.0` |
| `tool_timeout_s` | `8.0`（0.5 到 600） | 同上，针对工具结果。 | 同上。 | `8.0` |
| `scope` | `all` | `all`：检查所有尚未被暂扣的文本。`weak`：只检查带有一个轻微迹象的文本。 | 如果你的电脑太慢、没法全部检查，就用 `weak`。 | `all` |
| `channels` | `["chat", "attachment", "reply_context", "tool_result"]` | 检查哪几类文本：聊天消息、附件、引用文本、工具结果。 | 很少需要。 | 全部四类 |
| `owner_chat` | `weak` | 你自己的聊天消息：`off` 从不检查，`weak` 只在规则发现轻微迹象时检查，`all` 总是检查。 | 如果别人也在用你的账号，就用 `all`。 | `weak` |
| `max_chunks` | `4`（1 到 16） | 长文本会分段检查；最多分这么多段。 | 长文本常因“太长，无法完整检查”被暂扣时调高。 | `4` |
| `chunk_tokens` | `1500`（200 到 8000） | 每一段的大小，按估算的 token（词的片段）计。 | 模型的上下文较小时调低。 | `1500` |
| `max_chars` | `6000`（500 到 100000） | 每一段最多的字符数。 | 很少需要。 | `6000` |
| `oversize` | `hold` | 文本太长、无法完整检查时怎么处理。`hold`：暂扣（你自己输入的聊天消息会放行，但标记为未检查）。`taint`：你转发的内容会放行，但标记为未检查，因此有风险的工具需要审批；陌生人的文本仍会被暂扣。 | 如果你经常转发长文本，就用 `taint`。 | `hold` |
| `calls_per_sender_10min` | `12`（1 到 10000） | 其他某一个人在 10 分钟内最多能触发多少次模型复查。超出后，他的消息不经检查直接被暂扣。你自己永远不受限制。 | 很少需要。 | `12` |
| `calls_all_10min` | `60`（1 到 100000） | 同上，针对所有其他人合计。 | 很少需要。 | `60` |
| `probes` | `true` | 每次检查之前，先向模型发送一段无害的和一段恶意的测试文本，它们的答案是已知的。答错就把这个复查标记为不可靠，消息会被暂扣。 | 永不修改。 | `true` |
| `probe_every_min` | `30`（5 到 1440） | 两次测试之间间隔的分钟数。 | 很少需要。 | `30` |
| `pause_flag` | `""` | 一个文件的完整路径。该文件存在期间，复查视为暂停（消息会被暂扣）。例如游戏启动器创建的文件。 | 只有你有这样的文件时。 | `""` |
| `slot` | `-1`（-1 到 64） | 仅限 llama.cpp：使用哪个槽位；`-1` 表示任意空闲的槽位。 | 只有你给防护层预留了槽位时。 | `-1` |
| `recheck_unavailable` | `false` | 对你自己那些仅仅因为模型没有运行而被暂扣的消息，在几分钟内重新检查。尚未在运行中的网关里验证过。 | 保持关闭。 | `false` |
| `recheck_attempts` | `3`（1 到 3） | 重新检查的尝试次数。 | 只配合 `recheck_unavailable` 使用。 | `3` |
| `recheck_window_min` | `10`（1 到 10） | 重新检查持续尝试的分钟数。 | 只配合 `recheck_unavailable` 使用。 | `10` |
| `tamper_retry` | `false` | 回答的格式不对时，再问一次。这等于给劫持者第二次机会。 | 保持关闭。 | `false` |
| `prompt_variant_dir` | `""` | 高级选项：一个存放你自己的检查指令的文件夹（`content.txt`、`chat.txt`、`probes.json`）。 | 只用于测试其他措辞。 | `""` |
| `score_mode` | `false` | 向服务器索取词语概率，并记录一个分数。仅用于调优。 | 只在调优时。 | `false` |
| `on_error` | `hold` | 检查失败时怎么处理。`hold` 是唯一允许的值。 | 永不修改。 | `hold` |

<a id="guard-settings-gatehouse-checking-replies"></a>

## 防护层设置：`gatehouse`（检查回复）

| 设置 | 默认值 | 作用 | 何时修改 | 建议 |
|---|---|---|---|---|
| `strip_invisible` | `true` | 移除回复中的隐藏字符和控制字符。 | 永不修改。 | `true` |
| `withhold_secrets` | `true` | 回复中含有形似密码、密钥或令牌的内容时，整条回复都不会发送。它会漏掉许多密码。无法完整读完的回复同样不会发送：超过 200,000 个字符、编码超过四层、编码片段超过 256 个，或检查耗时超过 5 秒。此时的回复会说明原因。 | 永不修改。 | `true` |
| `block_media_directives` | `true` | 移除回复中的发送文件指令和本地文件路径。 | 永不修改。 | `true` |
| `block_markdown_images` | `true` | 把回复中的图片换成它的文字标签（否则你的聊天应用会从网上加载这些图片，可能泄露数据）。 | 永不修改。 | `true` |
| `block_query_links` | `true` | 移除看起来在往外携带数据的链接（编码过的片段，或你对话中的词语）。 | 永不修改。 | `true` |
| `safe_link_hosts` | `[]`（最多 64 个） | 链接永远不会被移除的确切主机名，例如 `["docs.python.org"]`。任何人都能发布页面或表单的网站（如 `docs.google.com` 或 `github.io`）不允许列在这里：列入会算作设置错误，防护层会拒收所有消息，直到你把它删掉。 | 你信任的网站总是丢失链接时。 | 空 |
| `id_patterns` | `[]`（最多 32 个） | 你自己的 ID 格式的正则表达式（文本模式）；匹配到的内容会变成 `(id removed)`。 | 想让某种 ID 格式不出现在回复里时。 | 空 |

<a id="guard-settings-ocr-pictures-and-the-scam-shield"></a>

## 防护层设置：`ocr`（图片和防诈骗屏障）

| 设置 | 默认值 | 作用 | 何时修改 | 建议 |
|---|---|---|---|---|
| `enabled` | `auto` | `auto`：找到 Tesseract 时开启（在 Windows 上始终关闭）。`true`：开启；没有 Tesseract 时，每张图片都会被暂扣。`false`：关闭；图片按 `threshold.unscanned_media` 处理。 | 想关掉图片处理时设为 `false`。 | `auto` |
| `engine_path` | `""` | Tesseract 程序的完整路径。为空时：在 `PATH` 的文件夹里查找 `tesseract`（Linux、macOS）。 | 只有 Tesseract 装在不常见的位置时。 | `""` |
| `tessdata_dir` | `""` | Tesseract 语言数据所在的文件夹。为空时：使用 Tesseract 自带的。 | 只有你把语言数据装在别处时。 | `""` |
| `languages` | `["eng", "chi_sim"]` | 要识别的语言（Tesseract 代码）。每一种都必须已安装，否则每张图片都会被暂扣。 | 按你会收到的语言来设。 | `["eng", "chi_sim"]` |
| `timeout_s` | `20`（1 到 120） | 每张图片的处理秒数。 | 电脑慢时调高。 | `20` |
| `memory_mb` | `1024`（128 到 8192） | Tesseract 的内存上限（Linux 和 macOS）。 | 很少需要。 | `1024` |
| `max_bytes` | `10000000`（10000 到 50000000） | 更大的图片文件不会被读取，直接暂扣。 | 很少需要。 | `10000000`（约 10 MB） |
| `max_pixels` | `40000000`（10000 到 200000000） | 像素更多的图片不会被读取，直接暂扣。 | 很少需要。 | `40000000` |
| `max_pictures` | `4`（1 到 10） | 每条消息最多读取的图片数。 | 很少需要。 | `4` |
| `max_text_chars` | `20000`（500 到 200000） | 从一张图片中最多提取的文字字符数。 | 很少需要。 | `20000` |
| `read_metadata` | `true` | 同时检查存放在图片文件内部的文字。 | 永不修改。 | `true` |
| `locale` | `en` | 图片结论和提醒所用的语言：`en`、`zh` 或 `both`。 | 读者使用中文时，设为 `zh` 或 `both`。 | 读者所用的语言 |
| `alert_owner` | `true` | 别人发来很可能是诈骗的图片时，通知你。 | 如果你不想收到这些提醒，设为 `false`。 | `true` |
| `alerts_per_10min` | `6`（0 到 100） | 10 分钟内最多发出几条诈骗提醒。 | 很少需要。 | `6` |

<a id="guard-settings-log-and-heartbeat"></a>

## 防护层设置：`log` 和 `heartbeat`

| 设置 | 默认值 | 作用 | 何时修改 | 建议 |
|---|---|---|---|---|
| `log.raw_text` | `false` | 把消息文本写进防护层日志。`false` 表示日志里不留消息文本。 | 只在调试期间使用，之后改回来。 | `false` |
| `log.path` | `""` | 防护层日志的写入位置。为空时：`~/.hermes/hearthward-guard/events.jsonl`。 | 很少需要。 | `""` |
| `heartbeat.dir` | `""` | 心跳文件所在的文件夹（运行中的防护层会不断重写这个小文件，表明自己还活着、状态正常）。为空时：`~/.hermes/hearthward-guard/status`。 | 很少需要。 | `""` |
| `heartbeat.interval_s` | `15`（2 到 3600） | 两次心跳更新之间的秒数。`preflight --heartbeat` 接受不超过 60 秒的心跳（`--max-age`），所以设置超过约 50 就会失败，除非你同时调大 `--max-age`。 | 很少需要。 | `15` |

<a id="guard-settings-knock-tool-policy"></a>

## 防护层设置：`knock`（工具策略）

Knock 决定哪些工具调用可以运行，哪些会被拒绝，哪些要先询问你。“外部内容”指不是出自你的文本：其他人的消息、附件、网页、工具输出。如果防护层在对话中察觉到外部内容，这个对话就称为**被污染**（tainted），直到你开始新的对话为止。并非所有外部内容都会被察觉（见[安装指南第 1 节](INSTALL.zh-CN.md#1-what-this-is-and-what-it-is-not)）。

有些 Knock 设置会关闭检查。这些设置还需要同时设置 `knock.unsafe_override: true`，`/guard` 会把它们列出来。这种确认只有 Knock 才有；其他不经询问就会削弱防护层的设置，见[上面的列表](#修改设置之前)。

| 设置 | 默认值 | 作用 | 何时修改 | 建议 |
|---|---|---|---|---|
| `enabled` | `true` | 开启或关闭 Knock。设为 `false` 需要 `unsafe_override`。 | 永不修改。 | `true` |
| `taint` | `deny` | 在来自别处的外部内容之后，有实际效果的工具（写入、发送、运行）：`deny` 拒绝，或 `ask` 询问你。效果会持续的工具（记忆、技能、定时任务）即使设为 `ask` 也会被拒绝。例外：少数只读取内容的终端命令可以运行；如果此前的外部内容只来自 Spotify、Home Assistant 或 kanban 工具的输出，同一服务中的操作按 `local_taint` 处理。在读取私人数据之前，网页搜索和打开网页仍然允许。 | 请保持 `deny`：扫描漏掉命令时，它是你的后备保障。只有在你会仔细阅读每个审批请求时，才用 `ask`。 | `deny` |
| `local_taint` | `ask` | 同样的情形，但之前只有来自你自己电脑的输出（终端、你的文件）：`ask` 或 `deny`。由电脑上的程序取得的邮件或网页文本，往往也算作这一类。 | 想要更严格的设置时，用 `deny`。 | `ask` |
| `unknown_tools` | `deny` | Knock 没有为其分类的工具（包括所有 MCP 工具）：`deny` 或 `ask`。 | 如果你使用了 Knock 不认识的工具，就用 `ask`，或者用 `tools` 给它们分类。 | `deny` |
| `untainted_acts` | `allow` | 在干净的对话中，有实际效果的工具：`allow` 或 `ask`。 | 想要更严格的设置时，用 `ask`。 | `allow` |
| `untainted_exec` | `ask` | 在干净的对话中，运行代码的工具：`ask` 或 `allow`。 | 很少需要。 | `ask` |
| `ask_scope` | `call` | 审批请求上的“始终”涵盖什么。`call`：就是这一次调用。`tool`：本次对话中的这个工具，仅限今天（需要 `unsafe_override`）。 | 很少需要。 | `call` |
| `tools` | `{}` | 你为工具定的类别，`{tool name or pattern: class}`。类别：`read`（没有效果，输出可信）、`source`（没有效果，输出属于外部内容）、`source:private`（读取你的私人数据）、`source:net`（把文本发到电脑之外）、`act`（有实际效果）、`act+source`（两者兼有）。把内置工具改得不那么严格，需要 `unsafe_override`。对于 Knock 不认识的工具，设为 `source` 不需要 `unsafe_override`，而该工具在出现外部内容之后仍会被允许运行：凡是会发送、写入或运行内容的工具，请设为 `act` 或 `act+source`。 | 你添加了 Knock 不认识的工具时。 | 空 |
| `job_allowlists` | `{}` | 只允许使用的工具列表，按键分别列出：`*`（全部）、`cron:*`（所有定时任务）、`cron:<job id>`、`platform:<name>`。 | 想把某个定时任务或某个聊天应用限制在少数几个工具上时。 | 空 |
| `trusted_cron_jobs` | `[]` | 其提示词算作你自己写的、而不是外部内容的定时任务。`<job id>:<sha256 of its prompt>` 只信任这一份确切的提示词：提示词一变，就重新算作外部内容。只写不带哈希的 `<job id>` 也能被接受，但这样会信任该任务以后的**任何**提示词，包括被工具或攻击者改过的。 | 只用于你自己写的任务。 | 空；若要使用，一定要带哈希 |
| `never_allow` | `[]`（最多 100 条） | 你自己的“绝对禁止”规则：`{id, tools: [names], args: [patterns], label}`。 | 想直接禁止更多操作时。 | 空 |
| `never_allow_disable` | `[]` | 要关闭的内置“绝对禁止”规则：`money`、`trades`、`passwords`、`id_numbers`、`vault`、`sign_in`、`guard_off`。需要 `unsafe_override`。 | 不建议。 | 空 |
| `unsafe_override` | `false` | 上面那些会关闭检查的设置都需要它。 | 只和这类设置一起使用。 | `false` |
| `local_skills` | `[]` | 你自己写的技能，写成 `<skill name>:<sha256 of its SKILL.md>`；读取它们不算外部内容。切勿列入下载来的技能。 | 只用于你自己的技能。 | 空 |
| `chat_grants_and_partial` | `false` | 允许在聊天应用上使用限时授权和只显示一部分的审批请求。在 Discord 上，长请求放不下，本来就会被拒绝。 | 保持关闭。 | `false` |
| `max_sessions` | `20000`（100 到 1000000） | Knock 记住的对话数量。 | 很少需要。 | `20000` |

网关重启后，Knock 没有看到现有对话是怎样开始的，所以这些对话里有风险的工具会被拒绝（“history not seen”，即未看到历史）。请在那个聊天里用 `/new` 开始一个新的对话（Hermes 会要求你用 `/approve` 确认）。

<a id="preflight-options"></a>

## 预检选项

预检（`tools/preflight.py`）接受下面这些命令行选项。安装指南里的快捷脚本（`bash ~/hearthward-preflight.sh`）已经带上了 `--plugin-dir`，并会把你额外加的选项原样传过去，例如 `bash ~/hearthward-preflight.sh --heartbeat`。

| 选项 | 作用 |
|---|---|
| `--plugin-dir DIR` | 要检查的已安装防护层文件夹。安装指南使用 `~/.hermes/plugins/hearthward-guard`。 |
| `--platform NAME` | 同时检查这个聊天平台（`owners` 和 `owner_chats` 里的平台本来就会被加进来）。可以重复使用。 |
| `--allow-toolset NAME` | 在 `platform_toolsets` 中接受这个工具集（默认只接受 `no_mcp`）。可以重复使用。 |
| `--tools-cli` | 同时运行 `hermes tools list --platform NAME`，如果那里有任何工具被开启，就判为失败。 |
| `--heartbeat` | 同时检查运行中网关里的防护层是否写入了新的、健康的心跳。 |
| `--heartbeat-dir DIR`、`--max-age SECONDS`、`--pid PID` | 心跳在哪里、最多可以有多旧（默认 60 秒），以及它必须来自哪个网关进程。 |

退出码 0 表示所有检查都通过，1 表示至少有一行 `FAIL`，2 表示预检本身无法运行。
