# Echo Pilot 本地求解器

这个程序只接收数据和返回策略。它不抓屏，不向游戏发送输入，不监听网络，也不会自行写入日志。由上层程序启动并保持运行即可。关闭标准输入会使它退出。

## 协议

标准输入和输出都使用 UTF-8 编码，每行一个完整 JSON 对象，行尾换行。请按请求顺序逐行读取应答。每次都传完整配置，相同配置复用上次的策略缓存。这里只演示强化模式。

2.1.4 的默认规则为 `xwuid`。桌面端通过 `rating.xw_config` 生成角色与 COST 对应的档位表。`xwuid.base` 是模板分母，`xwuid.main_cents` 是主属性和固定属性的百分之一分，`xwuid.rows` 按 `stats.json` 的顺序提供 13 个整型档位数组，逐条截断后求和。引擎在计算策略前校验档位和主属性合计。示例 A 依此计 30.14 分。

下面保留「心」的经典 `qq_bot` 4C 暴击或暴击伤害预设，目标为 35 分。它沿用 Echo Studio 的归一化计算，便于复现历史版本。

```json
{"config":{"mode":"upgrade","scoring":"qq_bot","weights":[2,1,1.15,0,0,0.11,0,0,0.2,0,0,0.814,0],"main_score":14.75,"max_score":50,"target":35,"costs":[0,1,0,1000]},"echo":[[0,99],[1,174],[7,430],[3,100]]}
```

- `presets.json` 提供 578 个角色变体，选中后可直接使用该行的 `config`，再按需修改 `target` 和 `costs`。资源权重依次为胚子、调谐器、特级密音筒、频整器。默认仅优化调谐器消耗，强化模式不使用频整器。
- `echo` 按实际开出顺序排列，每项是「词条序号、整数数值」。序号是 `stats.json` 从 0 开始的下标。5、6、7 表示固定攻击、防御、生命，其余百分比数值放大十倍。暴击 9.9% 写成 `[0,99]`。任何数值必须属于对应的 `values` 数组，每类词条最多出现一次。
- `echo: []` 代表一个确定无词条的新胚子。读屏失败时应暂停，不能伪装成新胚子。
- 强化模式的 `decision` 为 `upgrade`（继续）、`abandon`（停止投入）或 `keep`（满五条且达标）。停止投入不代表可以分解。示例应返回 `upgrade`、约 30.15 分和约 10.46% 的达标概率。
- `preview.score` 是当前总分，`preview.maximum` 表示该套评分体系的总上限，未扣除当前已经开出的词条。`current_probability` 表示从当前状态按策略走到达标的概率，取值 0 至 1。判断应使用 `decision`，避免显示分数的舍入误差。
- `resources.echoes`、`tuners`、`tubes` 是从新胚子起算，每获得一件成品的长期平均消耗，计入失败回收。它们不代表这次点击需要的材料。实际每次调谐使用 10 个调谐器，五段原始经验分别为 4500、12000、23500、39500、63500。手头预算应按未回收的实际消耗计算。
- 输入格式错误、重复词条、非法档位、不可达目标等会返回 `{"error":{"code":"...","message":"..."}}`。错误、超时、输出损坏、未知决策均应由上层停止操作。请勿将重抽模式或联合模式的建议直接用于强化操作。

## 复现

本地便携包已编译 Windows x64 程序，无需安装 Rust 或 Python。Git 仓库版可按根目录 README 的步骤编译。以下命令仅供开发者在配置了 Rust 1.96 和 Python 3.10 及以上版本的环境中复现。在 source 目录下执行，构建缓存和临时目录请指向 F 盘。

```powershell
cargo build --release --locked
cargo test --workspace --release --locked
python -B build_catalog.py
python -B verify.py
```

`build_catalog.py` 会在上一级目录重新生成两份 JSON 文件。`verify.py` 默认检查上一级的成品，可选传入自编译的程序路径。随附版本已经通过 26 项 Rust 测试和本地 10 个 JSONL 样例，含视频中的两组对照、非法档位、重复词条和缓存恢复。已按原版网页的 buildPresetList 核对全部 578 项的角色、变体、评分体系、权重和主词条分。

## 来源和许可

- [Echo Studio v3.1.0](https://github.com/2-07665/ww-echo-policy-calculator/tree/v3.1.0) 提供 echo_app、数据包 2026.10.19.1 和评分预设规则。保留其 MIT 许可。
- [echo-policy 72ec29f](https://github.com/2-07665/echo-policy/tree/72ec29f7346640ba3d660eb9fb48dc82bfa0d9b9) 提供原始求解和资源消耗算法，保留其 MIT 许可。`echo_policy` 保留原始算法，`echo_app` 增加小维档位计分与校验。构建清单改成使用随附本地依赖，另加逐行 JSON 接口及数据导出工具。
- XutheringWavesUID 权重快照的 GPL-3.0 许可、数据来源、原始快照与生成脚本位于 `licenses/weights`。Rust 标准库及依赖许可在 `licenses`。各数据来源按其自身许可保留。
