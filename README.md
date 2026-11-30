# 蓝色鲸鱼女仆 · 3D 角色生成流水线

> 从一张二次元立绘到可用的 3D 模型和四视角渲染图，一条命令完成。
> 全程本地运行（ComfyUI + Blender），不依赖任何云服务。

![两个角色](images/01_two_characters.png)

## 这是什么

一个**能跑通的、可复现的**图生 3D 流水线实例。不是论文复现，是我为了做自己的角色模型，
花了几天把开源工具串起来、把坑都踩了一遍之后的工程记录。

输入：一张干净白底的角色立绘
输出：`.blend` + `.glb` + 四视角渲染（带描边）

```bash
python pipeline/service.py gen --image 角色图.png --name whale --steps 24
```

## 效果

| 四视角 | 卡通渲染 |
|---|---|
| ![四视角](images/02_four_views.png) | ![卡通](images/03_toon_style.png) |

| 水密化（边界边 57 万 → 33） | 换图即换角色 |
|---|---|
| ![remesh](images/04_remesh_watertight.png) | ![sakura](images/07_sakura.png) |

## 流水线结构

```
参考图
  │
  ├─[可选] SD 重绘 ── MeinaMix V10 + ControlNet lineart
  │                    把参考图重绘成干净白底图（能显著减少 3D 生成的外围灰片）
  │
  ├─ Pixal3D 图生 3D ── 1024_cascade / steps24 / camera_mode=moge
  │                      camera_resolution=1024 / background_mode=auto_remove
  │                      max_num_tokens=49152
  │                      └─ RemeshMesh(solid) 水密化 + 贴图 2048 烘焙
  │
  └─ Blender 收尾 ──── 导入 → 焊接 0.2mm → 法线重算 → 材质转 Emission
                        → 四视角 EEVEE 渲染（透明底）+ numpy 膨胀描边
```

## 环境要求

| 项 | 版本/要求 |
|---|---|
| Windows | 10 / 11 |
| Python | 3.12（ComfyUI 用 `C:\ai\py312`） |
| ComfyUI | 0.46.x，端口 8189 |
| Blender | 4.5 LTS |
| 显卡 | 8 GB 显存起步（测试用 RTX 4060 Laptop） |
| 内存 | **16 GB 起步，跑之前尽量空出 8 GB** |
| 页面文件 | **固定 40 GB**（Pixal3D 权重 22.4 GB > 物理内存） |

### 需要的模型

| 模型 | 放哪 | 大小 |
|---|---|---|
| `meinamix_v10.safetensors` | `models/checkpoints` | 3.3 GB |
| `control_v11p_sd15_lineart_fp16.safetensors` | `models/controlnet` | 0.7 GB |
| Pixal3D（`TencentARC/Pixal3D`） | `models/Pixal3D` | ~21 GB |

## 快速开始

```bash
# 1. 启动 ComfyUI（首次会加载模型）
python pipeline/service.py start

# 2. 生成一个角色
python pipeline/service.py gen --image 你的图.png --name 角色名 --steps 24

# 3. 用完释放（这一步很重要，见下方「温馨提示」）
python pipeline/service.py stop
```

Windows 用户也可以直接双击根目录的 bat：

| 文件 | 作用 |
|---|---|
| `1-生成角色.bat` | 拖图 → 输名字 → 全自动 |
| `2-看状态.bat` | 看服务与显存状态 |
| `3-开工前释放.bat` | 只卸模型，保留进程 |
| `4-彻底关闭.bat` | 全释放，可以打游戏 |

## 实测性能

| 阶段 | 耗时 | 备注 |
|---|---|---|
| SD 重绘（可选） | ~40 s | |
| Pixal3D steps=24 | **11 min 40 s** | 显存峰值 7.4 GB |
| Blender 收尾 + 四视角 | ~1.5 min | 96 万面 |

> 同样的流程，在内存被占满时（只剩 1.7 GB）会慢到 **50 分钟以上**——原因见下。

## ⚠️ 温馨提示（血泪版）

### 1. 跑之前先关浏览器

Pixal3D 权重 **22.4 GB**，物理内存只有 15.2 GB，注定要走页面文件。

| 空闲内存 | 单步耗时 | 一个角色 |
|---|---|---|
| ≥ 8 GB | 8.5 s/it | **12 分钟** |
| 1–2 GB | 155 s/it | **50 分钟以上** |

差 18 倍，全是换页造成的。**关浏览器 = 省 40 分钟。**

### 2. 别动页面文件

40 GB 固定大小是必要的。砍小了她会直接崩，不是慢的问题。

### 3. `Planar` 化简会出黑三角

Blender 的 `Decimate(DISSOLVE)` 在曲面模型上会产生大量黑色三角面。
**默认 `--decimate 0` 不化简**，96 万面照样能用。

### 4. ComfyUI 接口超时 ≠ 卡死

重计算时 `/system_stats` 本来就不响应。判断死活看：

```bash
nvidia-smi --query-gpu=memory.used,utilization.gpu --format=csv
```

显存在波动、GPU 有利用率 = 正在算。

### 5. 显存不会自己回来

跑完模型还常驻在显存里（实测 5.6 GB）。打游戏前务必：

```bash
python pipeline/service.py stop
```

实测可降到 **608 MB**（Windows 桌面基线）。

## 踩过的坑

见 [docs/NOTICE.md](docs/NOTICE.md)，记录了 7 个具体的坑和修法，
包括「ComfyUI 返回 success 但什么都没产出」这种反直觉问题。

## 一个失败的方向（留作记录）

我一开始想**纯脚本程序化生成角色**（球体 + 旋转成型 + 参数化），
结果出来是这样的：

![程序化](images/06_procedural_head.png)

拓扑很干净（纯四边面，2 万面），但**观感远不如 AI 重建**。
所以最终路线定为「AI 重建 + 脚本收尾」，程序化那套只留着当低模占位。

![量化尝试](images/05_quantize_attempt.png)

贴图量化也试过（8 级 / 8 色调色板），结论：**颜色量化治不了空间上的花**，
后期统一改用干净立绘正投影。

## 目录

```
pipeline/
  service.py          开关：start / stop / free / status / gen
  make_character.py   一条命令出角色
  batch_make.py       批量（串行 + 日志）
  finish_blender.py   GLB 收尾 + 四视角渲染
  contact_sheet.py    多图拼图
  ui2api.py           ComfyUI UI 工作流 → API 格式转换器
docs/
  NOTICE.md           踩坑记录
  PARAMS.md           参数速查
images/               效果图
```


## 欢迎一起改

这套东西能跑，但**远没到"好"**。以下每一条都是真实的短板，欢迎任何人接着做：

### 最容易上手的改动

| 方向 | 现状 | 可以怎么改 |
|---|---|---|
| **侧面/背面质量** | 平面投影，侧面会拉花 | 加左右视图做四向投影，或用多视图重建的原始贴图混合 |
| **网格密度** | 96 万面，不能绑骨 | 做重拓扑（PolyQuilt / Quad Remesher），降到 1–2 万四边面 |
| **材质** | 纯 Emission 平涂，没有阴影 | 平滑法线场后加二值阴影，或手绘阴影贴图叠加 |
| **动画** | 静态 | 重拓扑后上 Rigify，做待机/转身 |
| **批量** | 串行，一次一个 | 任务队列 + 失败重试 + Web UI |

### 已知不 work 的尝试（别重复踩）

- `Decimate(COLLAPSE)` 削这个网格 → 会撕碎（UV 拆点 + 非流形）
- `Solidify` 加厚 → 碎网格上会炸出公里级尖刺
- 贴图量化（8 级 / k-means 调色板）→ 治不了空间上的笔触，反而更花
- 纯程序化建模（球体+旋转成型）→ 拓扑干净但观感差一个量级
- 四向投影（左右视图）→ SD 生成的侧视图比例对不上，反而污染正面

### 怎么贡献

1. Fork → 改 → PR，说清「改了什么、为什么、效果如何（带图）」
2. 只提 Issue 也行：贴一张效果图 + 你的参数，就能帮到别人
3. 不接受：纯换皮（只改颜色/名字）的 PR

### 如果你做出了更好的版本

**别藏着，开个 Issue 贴链接。** 这个项目存在的意义就是证明
「本地、免费、可复现」的图生 3D 是能做到的 —— 越多人踩坑，坑越浅。

## 许可

MIT。用到的模型请遵守各自的许可：
- Pixal3D (TencentARC) — 见其仓库
- MeinaMix — 见 Civitai 页面
- ControlNet lineart — 见原仓库

## 致谢

- [ComfyUI](https://github.com/comfyanonymous/ComfyUI)
- [Pixal3D](https://github.com/TencentARC/Pixal3D)
- [Blender](https://www.blender.org/)
