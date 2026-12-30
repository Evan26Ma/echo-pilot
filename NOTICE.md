# 声骸工坊 · 来源与第三方声明

本工具为非官方个人本地项目，与《鸣潮》、库洛游戏、Echo Studio、OK-WW 及小维机器人均无隶属或合作关系。游戏标题、角色、图像与游戏文字归相应权利人所有。第三方素材与开源组件分别遵循其原有权利和许可。若需另行发布，请先核对相关资源的使用条件，并保留各项版权与许可文件。

## 策略、数据与参考

- [视频《刷声骸的最优策略》](https://www.bilibili.com/video/BV12rJd6nEpd/) 对应的原始策略求解来自 [Echo Studio v3.1.0](https://github.com/2-07665/ww-echo-policy-calculator/tree/v3.1.0) 和 [echo-policy 72ec29f](https://github.com/2-07665/echo-policy/tree/72ec29f7346640ba3d660eb9fb48dc82bfa0d9b9)。本地 JSONL 接口、源码与许可在 `engine`。两个 Rust 库各自保留 MIT 声明。
- 经典预设的生成脚本、数据快照、GPL-3.0 许可和版本记录见 [权重来源](engine/licenses/weights/sources/README.md)。Wuwa Echo Tool 预设取自 [8f292f5](https://github.com/2-07665/WuwaEchoTool/blob/8f292f50f0df479689a57221dcc25c6b840aefcb/js/base.js)。
- 小维角色权重、图鉴及资料参考 [XutheringWavesUID](https://github.com/Loping151/XutheringWavesUID/tree/86bd326bd6613cf2eb0e5ee9aad2979d04e08200) 和对应公开资源。上游许可文本见 `engine/licenses/weights/sources/LICENSE-XWUID`，图像与数据说明见 [素材来源](data/art_sources.md)。攻略原始链接索引在 `data/guide-sources.json`，涉及金铃子、Moealkyne、库街区等来源。个别方案依据机制整理，界面已注明。机器人原分保留，应用按所选本地口径独立打分。
- 2.1.4 的小维单件计分参照 [公开单件评分实现](https://github.com/IceHe/okww-xwuid-echo-score/blob/d2181eecb7123db98e788aa54e7a4a9c31929ca1/echo-score/echo_score.py) 的 COST 基准、满级主属性及逐项截断规则，在 `rating.py` 和 `echo_app` 中独立实现。模板来自随附 `data/xwuid.json`。这是离线兼容实现，未连接线上机器人，无法保证不同模板或自定义权重下的分数相同。
- 操作流程参考 [OK-WW 的 EnhanceEchoTask](https://github.com/ok-oldking/ok-wuthering-waves/blob/5f5d58f31bf7d23aaf177919d0eb76dcf4aa87bf/src/task/EnhanceEchoTask.py)。本工具独立实现窗口绑定、图像核验、试按与逐段预算。未捆绑 OK-WW 程序。使用该项目公开历史画面做过离线测试，不能推定新版客户端兼容。

## 本地组件

| 用途 | 组件 | 随附说明 |
| --- | --- | --- |
| Windows 桌面宿主 | .NET Framework、Microsoft WebView2 SDK 1.0.2957.106 | `licenses/webview2-license.txt`、`licenses/webview2-notice.txt`。运行时由系统提供 |
| 运行与打包 | CPython 3.12.8、PyInstaller 6.21.0 | `licenses/python.txt`、`licenses/pyinstaller.txt` |
| 窗口识别与捕获 | pywin32 311、windows-capture 2.0.1 | `licenses/pywin32.txt`、`capture/windows-capture-LICENSE.txt` |
| 截图处理 | Pillow 11.3.0、NumPy 2.2.6 | `licenses/pillow.txt`、`licenses/numpy.txt` |
| 文字识别 | PaddleOCR 模型与字典、ONNX Runtime 1.30.0 | `model/PaddleOCR-LICENSE.txt`、`licenses/onnxruntime.txt`、`licenses/onnxruntime-notices.txt`。检测模型说明见 [IMPORTS.md](IMPORTS.md) |
| 策略求解 | Rust 及 Cargo 依赖 | `engine/licenses/rust`、`engine/licenses/rust-dependencies.txt`、`engine/source/Cargo.lock` |

## 数据与操作风险

界面素材、计算与 OCR 均使用本地文件。应用无需账号密码、机器人令牌或登录态。导入、读图与评分不会提交游戏操作。只有在后台强化页完成检查与确认后，才会向核验的游戏窗口发出相应操作。游戏更新、非标准布局、遮罩、延迟、OCR 误判或快捷键变化均可能造成识别失败或误操作。启动前请核对实际材料和游戏规则，自行决定是否使用。
