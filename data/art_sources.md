角色图像与攻略数据来源

本地素材来源于公开的 Loping151/XutheringWavesUID 仓库及其资源镜像。源码快照 86bd326bd6613cf2eb0e5ee9aad2979d04e08200，资源镜像 https://ww1.loping151.top/XutheringWavesUID/resource/，抓取时间 2026-12-29 UTC。

- art/avatars 来自 resource/avatar/role_head_<id>.png，已转透明 WebP。
- art/portraits 来自 resource/role_pile/role_pile_<id>.png，已转透明 WebP。
- art/echoes 来自 resource/phantom/phantom_<id>.png，用于首位声骸提示。
- data/roster.json 角色元数据来自 CharId2Data.json 和展示样例。
- data/echoes.json 记录公开声骸资料，rarity 取 intensityCode，cost 仅在展示样例可核对时填写，其余为 null，sets 取 group。
- 257 种声骸中有 137 种可直接核对 COST。其余 120 种按同一类别中已核对样本的一致值推算，使用独立字段 costHint。类别 0 对应 1C，类别 1 对应 3C，类别 2 与 3 对应 4C。某一类别的样本出现冲突后该类别将停止推算。此提示只用于图鉴、导入校对、配装匹配和评分，不作为后台强化的放行依据。
- data/guidenotes.json 是离线 OCR 后的人工核对摘要，不视为官方推荐，数值允许用户覆盖。

本项目只离线打包本地资源，不向资源服务回传账号、截图或游戏数据。分发时请保留上游许可证和本文件。
