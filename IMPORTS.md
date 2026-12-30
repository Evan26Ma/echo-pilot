# Echo Pilot v2 导入与评分图

`imports.py` 是离线、只读的导入层。它不读取窗口、不发送输入，也不会替用户把评分结论写回游戏。返回的每件草稿都可以在 UI 中校对后再评分或保存。

## 快捷复制粘贴上传

在桌面端界面中无需反复点选文件夹，支持直接用快捷键上传并触发离线识别评分：

- **`Ctrl + V`（直接粘贴截图 / 文本上传）**：
  - 截完图（Windows `Win + Shift + S`、微信/QQ 截图、Snipaste）或在文件夹中复制图片文件后，切回工坊直接按 `Ctrl + V`，即可自动上传图片并识别评分。
  - 在「角色配装」「声骸评分」「声骸库」及导入弹窗均生效；在「声骸评分」未聚焦输入框时，直接按 `Ctrl + V` 也可直接解析剪贴板中的小维单件文本或 JSON。
- **`Ctrl + U`（快速选图上传）**：在「角色配装」「声骸评分」「声骸库」页面直接弹出本地截图选择框。

所有图片与剪贴板内容仅在本机离线识别，不会上传网络，也不会写入 `user/echoes.json`。

## 支持的来源

- Echo Studio / OK-WW JSON。严格接受 `buffEntries` 中合法的 13 种词条 ID 和游戏档位。
- 小维 / XutheringWavesUID 公开面板 JSON。兼容 `role`、`roleName`、`phantomData.equipPhantomList`、`phantomProp`、`fetterDetail`、`mainProps`、`subProps`、`cost`、`level`。本机用公开测试 `map_1.json` 的 67 角色、335 件数据验证。
- Wuwa Echo Tool 或其他机器人导出的常见 `rows`、`substats`、`echoes` / `items` 结构。无法判明的条目可能被跳过，请对照来源核实已读件数和数值。
- 可粘贴中文或英文单件文本。支持 `COST`、`1C`、`3C`、`4C`、角色、套装、声骸名、主词条、数值、副词条和单件分数。识别歧义保留 warning。
- 评分卡截图。公开 XutheringWavesUID 风格的竖版面板会按单件卡片分离，最多 48 张卡。通用图片只按一件读取，建议裁成单件。识别到“综合评分”或角色面板区域时会停，不把面板数字冒充声骸分数。
- 游戏截图通过已有 `reader.Reader.preview` 读取背包/强化页，图片必须单独可核对。这里的导入函数不移动鼠标、键盘或窗口焦点。

## 返回数据

`parse_text(text)` 和 `parse_image(image, reader)` 均返回 `list[dict]`。每件包括

- `rows` 是 `[stat_index, integer_unit]` 副词条，适合传入 `rating.quick_score` 或既有求解器。百分比保留为 ×10 的整数，固定攻击、防御、生命保留原始整数。
- `cost` 是 1、3、4 或 `None`。`main` 是标准主词条名。
- `score` 是来源提供的单件原分。只有整套总分时留空，不能拿总分冒充单件分。
- `role`、`set`、`name` 是辅助信息。`warnings` 必须在 UI 中展示并允许手动改正。`source` 和 `raw` 用于审计。

只有来源分而没有副词条时，`rows=[]`，界面标记「仅原分」，包括原分为 0 的情况。批量清单会显示每件的小维重评或待核对试算值。

从 2.1.4 开始（2.2.0 继续兼容），声骸库的 `xwScore` 是按已保存角色、COST、主属性和副词条重新计算的小维单件分。加载旧库或恢复备份时，`xwScore` 和原方案下的 `total` 均根据词条重算，`item.score` 保留来源原分。导入时不会把外部总分当作本地计算依据。示例 01 的原分为 30.15，本地小维重评为 30.14。

## 图片模型

`model/card-det.onnx` 是延迟加载的 PP-OCRv4 文字检测模型，SHA-256 为 `D2A7720D45A54257208B1E13E36A8479894CB74155A5EFE29462512D42F49DA9`。只在无法用固定小维卡片布局时加载。模型来自本机 `rapidocr-onnxruntime 1.4.4` 的 `ch_PP-OCRv4_det_infer.onnx`，Apache-2.0。发行包保留已有 `model/PaddleOCR-LICENSE.txt`，未将 RapidOCR 运行库整体打进应用。

## 验证边界

公开面板测试图 `panel.webp` 来自 XutheringWavesUID 的示例资源。335 件公开样本中，320 件识别为完整五条，另外 15 件的满级辅助模板只有三条，已保留三条并警告。没有补造缺失词条。图片识别后可以预览分数，必须核对后才能保存或反查。导入数据不能直接授权游戏操作，后台强化需重新核验游戏窗口内的实际胚子。

文本和 JSON 使用 UTF-8，每次最多 8 MiB。PNG、JPEG、WebP、BMP 图片限 20 MiB、总计 3,000 万像素。图片原图、粘贴的原文及多余的面板字段不写入声骸库。声骸库仅保存核对后写入的结构化字段、评分方案和本地分数。请避免把账号或个人信息填进备注。

## 本地示例与备份

打开 `examples` 文件夹，依次可试单件中文文本、含 6 条记录的 `EchoPilot/2` 备份、模拟小维 `phantomData` 结构。备份恢复会重新校验档位并按当前规则计分。一次最多新增 500 件，超过时分批保存。备份文件名以 `EchoPilot-` 开头，默认在程序旁的 `user/exports` 中。恢复不会清空原有声骸库，也不会自动去重。
