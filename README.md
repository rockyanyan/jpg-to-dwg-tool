<div align="center">

<img src="docs/banner.png" alt="图片转 DWG · JPG to DWG Desktop" width="100%" />

<img src="https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="badge" />
<img src="https://img.shields.io/badge/v1.0.0-2ea44f?style=for-the-badge&logo=github&logoColor=white" alt="badge" />
<img src="https://img.shields.io/badge/7%20files-0ea5e9?style=for-the-badge&logo=files&logoColor=white" alt="badge" />
<img src="https://img.shields.io/badge/autocad-6366f1?style=for-the-badge" alt="badge" />
<img src="https://img.shields.io/badge/cad-6366f1?style=for-the-badge" alt="badge" />
<img src="https://img.shields.io/badge/dwg-6366f1?style=for-the-badge" alt="badge" />

</div>

---

# 图片转 DWG · JPG to DWG Desktop

> 把扫描的图纸、截图、手绘线稿，一键变成可在 AutoCAD 里继续编辑的 **DWG / DXF** 矢量文件。
> Windows 单文件绿色小工具，双击即用，无需安装、无需注册、无水印。

[![Platform](https://img.shields.io/badge/platform-Windows%2010%2F11-blue)](#)
[![Python](https://img.shields.io/badge/python-3.10%2B-green)](#从源码运行)
[![License](https://img.shields.io/badge/license-MIT-lightgrey)](#许可证)

📦 **[下载最新版 exe（GitHub Releases）](https://github.com/rockyanyan/jpg-to-dwg-tool/releases/latest)**

---

## 这个工具是做什么的

很多时候图纸只有一张图片：老图纸扫描件、PDF 截图、微信里传来的平面图、教科书上的示意图、手绘草图照片。图片是「像素」，CAD 里没法选中一根线、改一个尺寸、量一段距离。

本工具做的就是把图片**矢量化**：识别图中的深色墨迹，把细线提取成中心线、把实心区域沿边缘描摹成轮廓，再写成真正的 CAD 实体（多段线、直线、圆、圆弧、文字），输出可直接用 AutoCAD / 中望 / 浩辰 / LibreCAD 打开编辑的 DWG 或 DXF。

转换核心对应 [nasji.com 的 JPG to DWG](https://nasji.com/zh/jpg-to-dwg) 在线工具（Otsu 自适应阈值去噪 + 中心线化 + 边缘描摹 + OCR 文字识别），本项目在其公开免费接口之上，补齐了一个真正好用的**桌面端工作流**：批量队列、本地文件直出、转换结果可视化核对。

## 典型用途

| 场景 | 能解决什么 |
| --- | --- |
| 老图纸 / 档案扫描件复用 | 把只有纸质扫描件的建筑、机械、电气图纸转成 CAD 底图，在此基础上重绘或标注 |
| 截图里的平面图 | 从 PDF、网页、聊天截图里抠出户型 / 布置图，快速得到可量取的线框 |
| 教学与示意图重绘 | 把教材、论文里的示意图变成可编辑矢量图，改线宽、改颜色、加尺寸 |
| 批量整理素材 | 一次拖入几十张图排队转换，结果自动落在源文件旁边，不用反复开网页上传下载 |
| 描摹质量检查 | 用「叠加对比」把矢量线条压在原图上看偏了多少，再决定是否重扫 / 调阈值 |

⚠️ 适合**黑白线稿、蓝图、扫描图纸**这类对比清晰的图；照片、彩色渲染图、复杂阴影不适合直接矢量化，建议先做二值化预处理。

## 功能特性

- **多种输入**：拖放、点击选择文件、Ctrl+V 直接粘贴剪贴板截图；支持 `PNG / JPG / WEBP / GIF / BMP / TIFF / AVIF / SVG / ICO`，额外支持 `DXF → DWG`，单文件上限 100 MB
- **两种输出**：原生 **DWG 2018**（`AC1032`）或 **R2000 DXF**，随时切换；结果默认保存在源文件同目录，也可统一指定输出目录
- **批量队列**：一次加入多个文件，逐个转换，实时显示状态、进度条、线条数 / 点数 / 文字数 / 耗时；支持失败重试、打开文件、打开所在文件夹、随时停止
- **三模式预览**（对应网页版的看图体验，并做了增强）：
  - **原图** — 直接看输入图片
  - **矢量结果** — 解析真实生成的 DXF 几何，用 CAD 图纸样式绘制多段线 / 圆 / 弧 / 文字与图层配色
  - **叠加对比** — 自动检测原图墨迹外接框对齐矢量线条，滑块调原图透明度，直观检查描摹精度
- 预览支持滚轮缩放、拖动平移、双击适应窗口、深 / 浅图纸底切换；点击队列任意文件即可切换预览
- **命令行模式**，方便脚本 / 批处理调用：
  ```bat
  JpgToDwg.exe --cli 图纸.jpg --target dwg --out-dir D:\输出
  ```
- 界面为浅色现代风格：蓝色胶囊式 DWG/DXF 切换、云朵上传区、格式徽章、结果卡片；设置（输出格式、目录、图纸底色等）会本地记住

## 使用方法

1. 到 [Releases 页面](https://github.com/rockyanyan/jpg-to-dwg-tool/releases/latest) 下载附件 `JpgToDwg.exe`（单文件，约 65 MB；GitHub 附件名不支持中文，故保留英文名，附件标签里写了中文说明）
2. 双击运行（首次启动 Windows 可能弹出 SmartScreen 提示，选「更多信息 → 仍要运行」；这是未签名的个人开源小工具）
3. 把图片拖进窗口，或点上传区选择，或直接 `Ctrl+V` 粘贴截图
4. 选输出格式 `DWG` / `DXF`，需要的话指定输出目录
5. 点「开始转换」，完成后在右侧预览里切换「原图 / 矢量结果 / 叠加对比」核对效果
6. 在结果列表里点「打开文件」或「打开文件夹」拿成果

> **需要联网**：矢量化计算由 nasji.com 的免费公开接口完成，工具本身不落地任何账号 / 密钥。预览用的临时 DXF 只写在系统临时目录，不影响你输出的 DWG 文件。

## 从源码运行 / 重新打包

```bash
pip install PySide6 requests Pillow ezdxf pyinstaller
python img2dwg.py                 # 图形界面
python img2dwg.py --cli test_plan.jpg --target dwg --out-dir out
python make_icon.py               # 重新生成 app_icon.ico
python -m PyInstaller JpgToDwg.spec   # 打包单文件 exe（产物在 dist/）
```

依赖说明：`PySide6` 负责界面与预览绘制，`requests` 调用转换接口，`Pillow` 生成图标与辅助图像，`ezdxf` 解析 DXF 生成矢量预览。

## 项目结构

| 文件 | 说明 |
| --- | --- |
| `img2dwg.py` | 主程序：界面、批量队列、常驻工作线程、API 调用、DXF 解析与预览绘制、CLI |
| `make_icon.py` | 生成程序图标 `app_icon.ico` |
| `app_icon.ico` | 程序图标 |
| `JpgToDwg.spec` | PyInstaller 打包配置 |
| `test_plan.jpg` | 示例线稿图，可用于快速试跑 |
| `dist/JpgToDwg.exe` | 本地构建产物（不入库，正式成品见 Releases） |

## 实现要点

- 转换任务放在**单条常驻 QThread** 中，通过信号派发，避免反复创建 / 销毁线程导致界面卡死
- 矢量预览直接读取接口返回的 DXF，按实体类型还原几何，并按图层着色
- 叠加对齐时先算原图墨迹外接框，再把 DXF 包围框映射到同一区域，保证两张图能压在一起比
- 输出文件名自动避让，不会覆盖已有文件

## 许可证与来源

- 本项目代码按 **MIT** 许可开源，可自由修改与使用。
- 转换能力基于 [nasji.com/zh/jpg-to-dwg](https://nasji.com/zh/jpg-to-dwg) 提供的公开转换接口，请遵守其服务条款与频率限制；本项目与该站点无隶属关系。
