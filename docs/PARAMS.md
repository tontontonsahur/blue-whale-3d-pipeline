# 参数速查

## Pixal3DImageTo3D

| 参数 | 值 | 说明 |
|---|---|---|
| `pipeline_type` | `1024_cascade` | 1536 会 OOM |
| `steps` | 24 | 16 也能用，质量略降 |
| `camera_mode` | `moge` | 自动估计相机 |
| `camera_resolution` | 1024 | |
| `background_mode` | `auto_remove` | |
| `max_num_tokens` | 49152 | |
| `guidance` | 7.5 | |
| `texture_guidance` | 1.0 | |

## Pixal3DExportGLB

| 参数 | 值 |
|---|---|
| `decimation_target` | 1000000 |
| `texture_size` | 2048 |
| `remesh` | true（水密化） |

## Blender 收尾

| 步骤 | 参数 |
|---|---|
| 焊接 | `remove_doubles` 0.0002 |
| 法线 | `recalc_face_normals` |
| 化简 | **不做**（`--decimate 0`） |
| 材质 | 贴图 → Emission → 输出 |
| 渲染 | EEVEE NEXT，24 采样，720×900，透明底 |
| 相机 | 正面 180°（模型面朝 -Y），45°=135°，侧=90°，背=0° |
| 描边 | 渲染后 alpha 膨胀 3 px 涂黑合成 |

## SD 重绘（可选）

| 参数 | 值 |
|---|---|
| 底模 | MeinaMix V10 |
| ControlNet | lineart fp16，strength 0.85，end 0.85 |
| 采样 | dpmpp_2m + karras，steps 28，cfg 6.5 |
| denoise | 0.42（太高会改画风，太低去不掉灰片） |
