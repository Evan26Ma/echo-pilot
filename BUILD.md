# Echo Pilot / 本地构建

Windows x64，Python 3.12。将这些文件放在已有的 engine、model 目录旁。无需启动网页服务器。引擎另见 engine/README.md。

在 F 盘独立虚拟环境安装 requirements.txt 所列版本，将 TEMP、TMP、PYINSTALLER_CONFIG_DIR、PIP_CACHE_DIR 指向 F 盘临时目录。在项目目录运行以下命令。

```powershell
python -B engine/source/verify.py
python -B test_pilot.py
python -B pilot.py --verify
python -B -m PyInstaller --windowed --onedir --noupx --name EchoPilot --collect-binaries onnxruntime --exclude-module onnxruntime.tools --exclude-module onnxruntime.transformers --exclude-module onnxruntime.quantization --exclude-module onnxruntime.datasets --exclude-module onnxruntime.backend pilot.py
```

将 engine、model、licenses 和使用说明一起放在生成的 EchoPilot.exe 同级目录。--verify 使用内置案例和可选图片路径，写入「自检结果.txt」，不向游戏发送输入。

test_pilot.py 在模拟窗口里跑逻辑，真实求解器和本机 ONNX 模型均参与测试。测试用 game 截图不随包分发。可选 ECHO_TEST_IMAGES 环境变量指向 OK-WW 公开测试样图目录，未设置时跳过截图集。脚本和模型分离，不请求联网或管理员权限。
