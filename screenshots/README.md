# screenshots

本目录由以下命令生成（Windows，项目根目录）：

```bat
python tools/capture.py         REM 生成 01–09、size-*.png 与 layout_checks.json
python tools/contrast_check.py  REM 生成 contrast_checks.json
```

- 仓库通过 GitHub API 发布，仅提交文本文件（两份校验 JSON 已随仓库提交）；二进制 PNG 请在本地运行上面的命令生成，再执行 `git add screenshots && git commit && git push` 补传。
- `capture.py` 使用演示数据（`Store(demo=True)` + 临时数据目录），不会读写真实的 `%APPDATA%\ClearGaze` 数据。
- 生成的文件清单：`01-dashboard.png`、`02-filter.png`、`03-plan.png`、`04-stats.png`、`05-learn.png`、`06-settings.png`、`07-guide-eye.png`、`08-guide-rest.png`、`09-guide-move.png`、`size-1280x720-1080p150.png`、`size-1536x864-1080p125.png`、`size-1920x1080-1080p100.png`、`size-2560x1440-2k100-wide.png`、`size-3840x2160-4k100.png`。
