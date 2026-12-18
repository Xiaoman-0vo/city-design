# AutoCAD 本地绘图与 DWG 副本编辑

City Design 使用本机的 AutoCAD Core Console 执行受限的绘图计划。运行需要 Python 3.11–3.13 和可用的 AutoCAD 安装及授权。插件不附带 AutoCAD，也不需要 MCP 端口或私人项目目录。macOS AutoCAD 2024 已用合成图纸实测。Windows 路径发现和执行参数仍待原生验证。

## 先试一张小图

在插件目录运行以下命令。仓库用户先进入 `plugins/city-design`，Windows 可将 `python3` 改为 `python`。每次执行选择全新的输出目录。

```sh
python3 scripts/city_design.py cad doctor
python3 scripts/city_design.py cad create --input examples/cad-plan.json
python3 scripts/city_design.py cad create --input examples/cad-plan.json --execute --output room-01
python3 scripts/city_design.py cad inspect --source room-01/design.dwg --execute --output room-01-inventory
```

`doctor` 只查路径。安装多套软件时用 `--console` 指定可信的 AcCoreConsole 或 accoreconsole.exe 绝对路径，也可设置环境变量 `CITY_DESIGN_ACCORECONSOLE`。无 `--execute` 时只校验请求、读取输入指纹和显示计划，尚未读取原生对象或核对目标存在性。

[毫米示例](../examples/cad-plan.json)包含闭合墙线、玻璃线、圆桌和中文标注。另可直接使用项目内置的米制四栋楼示例。

```sh
python3 scripts/city_design.py demo --output demo-project
python3 scripts/city_design.py cad create --input demo-project/inputs/scene.json --execute --output buildings-01
```

## 输入和读取范围

- 新建请求用 `unit` 指定 `mm` 或 `m`，坐标为图纸单位，二维点写成 `[x,y]`。多段线可指定标高 `z`、厚度 `thickness` 和是否闭合 `closed`。每条多段线最多 256 个顶点。图层不存在时创建，已有图层沿用原名。
- 读取结果见 `entities.json`。它列出图层、单位和模型空间顶层对象，以实体句柄为键。LINE、LWPOLYLINE、CIRCLE、TEXT 额外回读端点或顶点、圆心与半径、插入点与文字等。其他对象仅提供基本身份、类型和图层。折线顶点不能还原弧段或变宽线。斜面对象坐标需要结合对象坐标系解释。
- 只处理可信、独立的 DWG。外部参照、代理对象、块内部、布局、关联尺寸及图纸依赖未做完整性验收。带这些内容的图纸先单独复核。不要把用户发来的命令脚本或可执行文件作为绘图计划。后台进程操作磁盘副本，不包含当前窗口未保存的更改。

## 修改已有图纸

将最新 `inspect` 结果的 `verification.json` 中的 `source_sha256` 与同次 `entities.json` 的实体句柄填入编辑计划。下面是结构示意，实际句柄和哈希必须替换。移动量是相对位移。删除只用于用户明确要求移除的实体。

```json
{
  "source_sha256": "<replace with 64 hex digits>",
  "unit": "mm",
  "edits": [
    {"handle":"A1","move":[350,-100],"layer":"家具桌椅","radius":720},
    {"handle":"A2","text":"工作室 02"},
    {"add":{"type":"LINE","layer":"A-DOOR","points":[[700,0],[700,900]]}}
  ]
}
```

```sh
python3 scripts/city_design.py cad edit --source room-01/design.dwg --input edit.json
python3 scripts/city_design.py cad edit --source room-01/design.dwg --input edit.json --execute --output room-02
```

同一句柄的操作写到一条记录。删除记录仅含 `handle` 和 `"delete":true`。编辑目标限上述四类及正向世界 Z 法线。文字限简单单行中英文、数字与部分符号。只对普通左对齐文字使用移动或改字。不同平台及字体仍需在目标软件中核对中文显示。

## 怎样判断成功

检查退出码为 0 且 `verification.json` 报告 `READBACK_PASSED`。新建和编辑会独立重开候选图的校验副本，比较单位、原有图层、顶层句柄集合及支持的实体字段。通过后复制 `design.dwg` 并核对文件指纹。只读盘点不会另存图纸。数值比对允许 1e-7 个图纸单位的序列化误差，该值只用于回读。

源文件变化、单位不符、未知句柄、异常编码、回读差异或已存在的输出目录都应先查原因。每个进程默认限时 90 秒，可用 `--timeout` 调整。出现 `TIMEOUT_UNCERTAIN` 时先检查本次日志和运行状态，避免重复写入。日志、脚本、对象清单和校验记录可能含私人内容，仅留在本地。脚本记录中的临时路径已失效。另存版本的兼容性、文字显示、出图和打印需要单独检查。
