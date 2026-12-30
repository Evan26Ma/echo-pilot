# 声骸工坊 · Echo Pilot 2.0.0

个人本地使用的 Windows x64 桌面工具。解压整个便携包，在可写的 F 盘目录双击 `EchoPilot.exe`。无需安装 Python，无需登录。详细操作和游戏内准备见 [使用说明](使用说明.txt)，可导入的数据见 [导入说明](IMPORTS.md)。

## 先试配装和评分

1. 在头像栏搜索角色，选一套队伍。点击「合鸣与技能效果」查看套装和首位技能。点任意一个槽位查看主词条。
2. 到「声骸评分」载入「视频示例」两组数值，观察相同词条类别、不同档位的判断区别。也可粘贴截图、粘贴小维文字或导入 JSON。自行核对识别结果后保存。
3. 导入 `examples/02-六件挑五件.json`，按「心 · 电磁主输出」挑五件。需要 130% 效率，角色、武器等已提供 110% 时，给声骸填 20 即可。结果只汇总声骸本身提供的属性，不改变游戏装备。
4. 「这件适合谁？」按候选方案重新算单件。查看命中条件时留意实际合鸣与首位物种。角色、配队与评分规则会影响结果，来源原分单列。

## 计算边界

- 角色与攻略为本地快照。63 个角色形态共有 170 套方案，允许 43311、44111 和 3C 首位。6 套采用机制推导。版本、武器、共鸣链与手法可能改变优先级。
- 强化建议来自 [本地求解器](engine/README.md)。概率取决于目标分、当前词条、权重和资源偏好。长期均值计入失败回收，当轮预算按实际提交前的估算用量预留。
- 小维权重使用满级主属性和实际已开副属性。小维原分受机器人版本影响。配队优先级使用主词条 10 分与副词条 40 分的独立参考尺度。五件比较使用统一配队规则，不混加不同来源的分数。
- 配装选择先检查同物种去重、首位、套装和 COST，再考虑效率下限和总分。缺件或效率不足时会显示差额。这里的分数不能代替伤害计算或循环测试。

## 后台强化的边界

这项实验功能需要在简中客户端中先做好筛选和材料设置。只读检测只检查背包。试按入口只允许一次「培养」点击。两种检查均不能验证材料种类，试按通过也不代表游戏接受后续后台操作。

实际强化必须重新检查、确认预算并经过倒计时。默认 1 件、10 调谐器、4,500 估算经验，最多尝试 +5。默认不标弃，不执行分解。可以按住 F8 或点「立即停止」阻止后续操作。已经提交的操作无法撤销。第三方操作可能引起材料损失或账号处罚。详见 [使用说明第五节](使用说明.txt)。

只绑定一个通过身份核对的窗口，使用 Windows Graphics Capture 获取客户区，输入通过 PostMessageW 发往同一窗口。没有激活游戏、模拟全局鼠标、进程注入或前台点击的回退路径。切进游戏、最小化、移动、帧缺失或识别矛盾会停止。游戏必须继续渲染且接受后台消息。验证使用公开样图和自建窗口，未在真实账号上消耗材料。

## 本地数据

正式记录在 `user/echoes.json`，备份和导出也在 `user` 下。换目录时请先退出程序并保留该文件夹。截图和粘贴原文不写入库。使用 WebView2 本地映射加载页面，没有额外 HTTP 服务。图像识别、求解和库存匹配都在本机运行。数据及第三方组件来源见 [NOTICE](NOTICE.md)。

## 从源码构建

以下在 Windows 11 x64、PowerShell 7、Python 3.12 x64、.NET Framework 4.8 和 WebView2 Runtime 上验证。构建脚本使用系统 Framework64 的 csc.exe 和 NuGet 的 Microsoft.Web.WebView2 1.0.2957.106。首次构建需要下载 SDK 和 Python 依赖。源码包已含离线素材、模型、窗口捕获模块及已编译的策略引擎。请在解压后的源码根目录执行。

```powershell
$t = 'F:\AI\tmp\echopilot2'
New-Item -ItemType Directory -Force -Path $t | Out-Null
$env:TEMP = $env:TMP = $t
$env:PIP_CACHE_DIR = "$t\pip-cache"
$env:PYINSTALLER_CONFIG_DIR = "$t\piconfig"
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:PYTHONUTF8 = '1'
py -3.12 -m venv "$t\env"
$p = "$t\env\Scripts\python.exe"
& $p -m pip install -r requirements.txt
& .\tools\build-package.ps1 -Python $p
```

产物位于 `F:\AI\tmp\echopilot2\EchoPilot`。更新 Python 后执行全量构建。只调整前端、宿主、文档或静态数据时可在原构建上加 `-OnlyContent`。重编 Rust 引擎请参阅 `engine/README.md`。更新资料时，先看 `data/art_sources.md` 和 `tools/snapshot.py`，再用 `plans.py` 检查并生成配队文件。

## 验证

```powershell
& $p -B -m unittest discover -v
& $p -B engine/source/verify.py
& $p -B tools/verify_models.py
& $p -B tools/test-package.py "$t\EchoPilot"
& .\tools\test-ui.ps1 -Package "$t\EchoPilot"
& .\tools\test-ui.ps1 -Package "$t\EchoPilot" -Profile
```

- 测试用 `--test` 隔离运行数据，并禁用真实游戏的读取、试按和启动。自建测试窗口需要有图形桌面的 Windows 会话。UI 自检会重建所测目录中的 `diagnostics` 测试库，请只在测试副本运行。
- 额外公开样本不随包分发。可选样本放在 `$t\imports` 的 `map_1.json`、`panel.webp` 和 `$t\win\fixtures` 的 `echo_enhance.png`、`find_add_mat.png`、`locked.png`、`dropped.png`。缺少样本时对应测试跳过。其他合成图及离线策略测试仍可运行。
- `-Profile` 单独采样宿主、WebView2、后台进程和已启动求解器的私有提交内存。与任务管理器默认的工作集口径不同。
- `tools/release.py` 从构建目录和源码目录按白名单生成便携包、源码包及校验文件。请给它一个新的空输出目录，避免覆盖现有记录。
