# 踩坑记录

按「现象 → 真因 → 修法」记，都是实际踩过的。

## 1. ComfyUI 返回 success，但没有任何产出

**现象**：提交工作流，`/prompt` 返回 prompt_id，history 状态 `success`，
但 `output/3d` 里没有 GLB，输出只有两个临时预览图。

**真因**：图的校验失败了，ComfyUI **静默忽略**了校验失败的输出节点，
不会返回 HTTP 错误。控制台里才会看到 `Failed to validate prompt for output XXX`。

**修法**：看 `node_errors`（`/prompt` 响应里就有），不要只看 status。

---

## 2. 官方 3D 模板跑不起来

**现象**：`3d_pixal3d_trellis2_image_to_model` 模板转换后提交，报一堆参数错。

**真因**（两个）：
- 它需要 `pixal3d_int8_convrot.safetensors` / `trellis_2_int8_convrot.safetensors`，本机没有
- 模板把 `PreviewImage` 当**图片源**接到 `ApplyTextureToMesh`，API 模式下预览节点输出无效

**修法**：改用 Saganaki22 的 `Pixal3DImageTo3D` + `Pixal3DExportGLB` 直连，参数明确。

---

## 3. GLB 生成了但脚本说「没有 GLB 输出」

**现象**：`output/3d` 里明明有新 GLB，脚本却报错退出。

**真因**：`Pixal3DExportGLB` 把路径放在 `outputs[*]["text"]`，
而脚本只扫了 `3d` / `images` / `result` / `gltf` 键。

**修法**：扫描键加上 `text`。

---

## 4. GLB 导入后满屏黑三角

**现象**：收尾脚本用 `Decimate(DISSOLVE, 10°)` 化简后，模型表面全是黑色三角。

**真因**：Planar 化简把相邻面合并成大 n-gon，法线/UV 插值崩坏，在曲面上尤为明显。

**修法**：默认 `--decimate 0` 不做化简。96 万面（blend 48.9 MB / GLB 42.1 MB）完全可用。

---

## 5. `Decimate(COLLAPSE)` 削到 31 万面就卡住

**现象**：给 ratio 0.055，结果仍是 315,964 面；再削也不动。

**真因**：网格是 glTF 导入时按 UV 拆点的（同位置多顶点）+ 存在非流形边，
边塌缩无法跨缝合并，形成下限。

**修法**：不要用 COLLAPSE 削这个网格。要么不动，要么用 DISSOLVE（但见第 4 条）。

---

## 6. 8.5 秒/步 变成 155 秒/步

**现象**：同样的参数，第一次 11 分钟跑完，第二次 50 分钟还没完。

**真因**：物理内存 15.2 GB，Pixal3D 权重 22.4 GB，本来就走页面文件。
当浏览器等程序占掉几 GB 后，物理内存只剩 1.7 GB，每一步都在疯狂换页。

**修法**：
- 跑之前关浏览器，确认空闲 ≥ 8 GB
- 页面文件保持 40 GB 固定，别砍

---

## 7. UI 工作流转 API 时参数整体错位

**现象**：转换器输出里 `steps` 拿到 `"fixed"`、`band` 拿到 `"solid"`、`padding` 拿到 2048。

**真因**：
- `KSampler` 的 `widgets_values` 在 `seed` 后面多一个 `control_after_generate`（值 `"fixed"`）
- 枚举 combo 的 spec 是 `[["a","b",...]]`，被误判成连线类型跳过了
- 动态 combo（`RemeshMesh.sign_mode`）要先取 key，再按选中项的子控件顺序取值

**修法**：见 `pipeline/ui2api.py`，按 schema 逐项消费，动态 combo 用扁平键 `name.sub`。

---

## 附：判断 ComfyUI 死活的方法

| 指标 | 在跑 | 卡死 |
|---|---|---|
| `nvidia-smi` 显存 | 6–8 GB 波动 | 不动 |
| GPU 利用率 | 20–100% 跳动 | 0% |
| `/system_stats` | 超时（正常） | 超时 |
| `output/3d` | 到点出现新文件 | 永远没有 |
