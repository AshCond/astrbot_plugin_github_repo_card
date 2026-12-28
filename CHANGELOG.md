# 更新日志

<!--
【给后续改这个仓库的 AI 看：渲染后用户看不到这段】

每个版本的每条记录都必须让读者能从用户可见结果追溯到变更原因和设计取舍；新增功能也要写清需求，不用空泛的「增强沉浸感」「提高智能度」代替证据。
- 一条只写一个可独立理解的行为变化，按「改动；原因：复现条件下的根因或明确需求；理由：为什么该方案能解决问题，以及刻意保留/限制了什么边界」组织。不要把无关模块、版本同步、打包过程或用户原话塞成一条。
- 修复项写清旧行为何时发生、修复后有什么可观察差异；新增项写清触发入口、作用范围和默认行为；删除/收紧项写清被移除的行为及其影响对象。涉及配置时列出键名、默认值/范围和旧配置升级行为；涉及数据格式、持久化状态、隐私隔离、权限或跨插件接口时，写清数据来源、兼容/失败边界，不宣称未验证的能力。
- 测试写在该版本独立的「测试」小节，记录实际运行的完整测试集及 RAN / FAIL / ERR；没跑的部分明确写出，不虚报通过。测试结果不写进功能条目。
- 不写与本次更新无关的文字：不写版本对齐/同步发版说明、过程复盘或「本次整理 / 清理」等元信息。
- README 与 metadata.yaml 的功能描述不写版本号（版本徽章、升级说明、更新节奏示例除外）；功能项不超过 20 字。只改与本次变更直接相关的文档段落。
-->

## 0.3.0

- 自动识别和 `/kantu` 现在兼容不带协议头的 `github.com/owner/repo`、`www.github.com/owner/repo`，以及漏写 `.com` 的 `https://github/owner/repo`、`github/owner/repo`；原因：聊天里真实出现过 `https://github/AshCond/astrbot_plugin_humanoid_life_pro`，旧正则强制要求 `https://github.com/` 导致整条链接被跳过；理由：把域名部分改成 `github(?:\.com)?` 并允许可选协议头和 `www.`，同时保留前后文搜索。
- 链接解析会去掉仓库名末尾误粘的句号、逗号等标点，`/kantu` 参数里链接前后带文字也能找到仓库；原因：旧正则把 `repo.` 整段当仓库名请求 404，且只取第一个空格前的 token；理由：先按链接搜索，再按 `owner/repo` 裸写法兜底，解析前统一清洗尾部标点。
- 修复不带协议头的 `www.github.com/owner/repo` 被解析成 owner=`www.github.com`、repo=`owner`；原因：旧逻辑只识别 `github.com/` 前缀；理由：统一交给同一个链接正则处理。
- 许可证不再只认 GitHub 返回的 `spdx_id`：遇到 `NOASSERTION` 或缺失时，插件会请求 `/repos/{owner}/{repo}/license` 拉取 LICENSE 原文，本地识别 MIT / Apache-2.0 / GPL / AGPL / LGPL / BSD / MPL / ISC / Unlicense / CC 等常见协议，修改过的 Apache 标注为 `Apache-2.0 (modified)`；原因：MIT 正文后附第三方声明的 LICENSE 会被 GitHub 判为 `NOASSERTION`，旧卡片直接显示「—」；理由：先认文件开头的 `SPDX-License-Identifier`，再按协议正文特征匹配，仓库没有 LICENSE 文件时显示「无许可证」，完全认不出时显示「自定义许可」。
- 重做卡片布局：中文标签、矢量图标、四宫格统计（星标 / 分叉 / 议题 / 关注）、话题标签、底部语言 / 许可 / 更新时间胶囊、圆角透明边；保留 5 套配色模板和原有配置；原因：旧卡片纯英文标签、留白多、底部三列拥挤；理由：用卡片化分区和图标提升可读性，中文字体缺失时自动回退英文。
- 仓库名自适应：标题先逐级缩小 `repo` 字号，最小 22px 仍放不下时再省略；原因：`AshCond/astrbot_plugin_humanoid_life_pro` 在 42px 下宽 927px，超过 764px 可用宽度被裁掉；理由：先缩字号再截断，尽量保留完整仓库名。
- 补充测试：覆盖无协议头 / 缺 `.com` / 标点 / 前后文 / Markdown 链接解析，许可证文本识别与兜底文案，长仓库名宽度约束，5 套模板渲染；配置 schema 与版本一致性检查继续保留。

测试：`python -m unittest discover -s tests` RAN 33 / PASS 33 / FAIL 0 / ERR 0；`python -m py_compile main.py card_render.py repo_parse.py` 通过。

## 0.2.0

- 新增卡片模板配置 `card_template`（默认 `dark`，可选 `dark`/`light`/`ocean`/`sakura`/`terminal`，中文别名同样可用）；原因：原先卡片只有一套固定深色配色，聊天场景下太单一；理由：把配色抽成模板表，默认值保持旧版观感，老配置无需迁移。
- `/kantu` 命令支持临时指定模板：`/kantu owner/repo 浅色`、`/kantu 浅色 owner/repo`、`/kantu owner/repo --style light`；作用范围仅本次命令，自动出卡片仍用配置的默认模板；理由：不改配置也能按场合换风格。
- 模板纳入缓存键：不同模板的同一仓库分开缓存，切换模板后不会拿到旧配色的缓存图；缓存上限与清理逻辑不变。
- 重写 metadata.yaml 的 desc/help 与 README：突出「贴链接直接出卡片、5 套模板、纯本地绘制」的使用价值；原因：市场描述没讲清它和点开网页/其他插件的差别；理由：把触发方式、模板与数据来源直接写在描述里。
- 新增 `tests/` 测试集：覆盖 5 套模板渲染、未知模板回退、别名解析、命令参数拆模板、配置 schema 与模板表一致、仓库解析。

测试：`python -m unittest discover -s tests` RAN 15 / PASS 15 / FAIL 0 / ERR 0；`python -m py_compile main.py card_render.py repo_parse.py` 通过。

## 0.1.1

仓库地址迁移到 AshCond：metadata.yaml 与 README 里的仓库、Issues 链接改为新账号；不改功能、配置与数据结构。

本插件无测试集；`python -m py_compile main.py card_render.py repo_parse.py` 通过。

## 0.1.0

首个版本。

- 显示名改为「GitHub解图」；插件描述只写名字与作用，「反馈与帮助更新」移到 README 底部
- 补充 MIT 许可文件 `LICENSE`，版权署名娜莉灵
- 聊天里出现 GitHub 仓库链接时**自动出卡片**，不需要发命令；命令 `/kantu` 同时保留，两者共用同一份缓存
- 自动识别只认完整链接（`github.com/owner/repo`），不认 `owner/repo` 裸写法，避免聊天里误判；机器人自己发的消息不会触发
- 新增配置：自动识别开关、单条消息最多出几张卡片、出卡片时是否拦住大模型回复
- `/kantu owner/repo` 命令（别名 `/repo`、`/看图`、`/仓库`），支持简写、`github.com/...` 与完整链接，链接后带 `/tree/main`、`?tab=...`、`.git` 尾巴都能正确识别
- 自行向 GitHub 接口拉取仓库数据，用 Pillow 现场绘制深色数据卡片：星标、分叉、未关闭议题、主要语言（官方配色）、开源许可、最近推送时间、所有者头像、描述
- 已归档仓库显示 `ARCHIVED` 标记
- 内存缓存（默认 30 分钟）+ 会话冷却（默认 3 秒），缓存上限 200 条自动清理
- 错误分级：仓库不存在/私有 → 明确提示；接口限流 → 提示并估算恢复时间；网络异常 → 提示稍后再试
- 可选 GitHub Token（额度 60 → 5000 次/小时）、可选代理、可选跳过证书校验
- 字体自动探测（微软雅黑 / Noto Sans CJK / 文泉驿等），缺失字形的字符自动跳过，避免整屏豆腐块；也可手动指定字体路径
- 绘图在独立线程执行，不阻塞事件循环
