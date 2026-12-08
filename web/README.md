# 3D 键盘网页与 Windows 记录端

首次运行上一级目录的 `安装键盘统计.cmd`。记录端启动后会自动计数，关闭或最小化窗口会隐藏到托盘。右键托盘图标可以暂停、打开桌面统计窗口、打开 3D 网页、配置开机启动或退出。使用方式见 [项目说明](../项目说明.md)。

- `recorder.py` 提供桌面记录端，保存每日汇总并启动本机网页。
- `windows_activity.py` 连接 Windows Raw Input，计算键位和鼠标计数，并采样电脑活跃时长与前台应用用时。
- `activity_data.py` 将每日汇总保存在 `%APPDATA%/KeyboardStatistics/activity.db`。网页在单独的只读连接上查询，接口仅监听 `127.0.0.1`。
- `server.py` 也可单独启动，读取旧 XAssistant 数据库。默认读取 `%APPDATA%\XAssistant\key_data.db`，或使用 `--db` 指定路径。

## 开发

```powershell
npm ci --cache ../.npm-cache
npm run dev
```

开发服务器的地址加 `?demo=1` 可查看示例。需要验证本机记录时，执行 `npm run build` 后重启记录端，再从记录端打开网页。

## 打包

在本目录运行 `./build_windows.ps1`，生成上一级目录的 `installers/KeyboardStatistics.exe`。脚本使用 Python 3.13 和 `requirements-build.txt` 中的 PyInstaller。
