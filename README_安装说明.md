# Map Scraper 安装与运行说明（Windows）

## 1. 先安装软件

### Python 3.12+
- 下载地址: https://www.python.org/downloads/windows/
- 安装时务必勾选: `Add Python to PATH`

### Google Chrome
- 下载地址: https://www.google.com/chrome/

## 2. 打开项目目录

把项目文件放到一个目录（例如 `F:\Map Scraper`），在该目录打开 `CMD` 或 `PowerShell`。

## 3. 一键安装依赖

运行:

```bat
setup.bat
```

该脚本会安装:
- `requirements.txt` 里的 Python 依赖
- Playwright 的 Chromium 浏览器组件

## 4. 启动应用

运行:

```bat
run_app.bat
```

该脚本会:
1. 自动以调试模式启动 Chrome（端口 `9222`）
2. 启动桌面应用 `app.py`

## 5. 首次激活

- 第一次启动会要求输入激活码
- 激活成功后会缓存本机授权，后续启动不再要求联网校验

## 6. 常见问题

### 提示找不到 Python
- 说明 Python 未安装或未加入 PATH
- 重新安装 Python，并勾选 `Add Python to PATH`

### 应用提示无法连接 Chrome 调试端口
- 确保 `run_app.bat` 已运行
- 或手动运行:

```bat
chrome.exe --remote-debugging-port=9222
```

