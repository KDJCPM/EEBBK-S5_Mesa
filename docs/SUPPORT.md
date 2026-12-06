# 支持范围

## 明确支持（构建层面）

| 项目 | 说明 |
| --- | --- |
| Mesa 26.3.1 固定源码 | 只从固定 commit 拉取并校验 |
| AArch64 ELF | `kgsl`/`drm` 两个 profile 均为原生 ARM64 构建 |
| A5xx Gallium Freedreno | Adreno 512 属 `CHIP.A5XX`，走 `fd5_screen_init()` |
| `kgsl` profile 离屏渲染入口 | surfaceless EGL + GLES2，真实 KGSL ioctl（第三方 fork 固定提交） |
| `drm` profile 完整平台 | MSM KMD，X11/Wayland/GLX/GBM（取决于内核） |

## 明确不支持

| 项目 | 原因 |
| --- | --- |
| Adreno 512 Vulkan / Turnip | 上游 Turnip 仅接受 generation 6/7/8；A512 为 gen5 |
| Zink 作为 Vulkan 后备 | 依赖 Turnip，故关闭 |
| `kgsl` profile 的 X11/Wayland 呈现 | 原厂 KGSL 不提供 KMS，窗口系统呈现需 DRM |
| 用 KGSL 生成 `/dev/dri` | 接口不同，不伪造节点 |
| 原厂 Android 9 图形栈直接使用本 Mesa | Android EGL/GLES/HWC/gralloc ABI 与 glibc Mesa 不同 |
| 原厂 Qualcomm 私有驱动的 glibc ABI | 需要 Android Bionic 与对应 gralloc 接口 |
| 未移植成功的 MSM DRM 内核上使用 `drm` profile | 先决条件不满足则无渲染节点 |

## 软硬件依赖

- `kgsl`：原厂 4.4 内核 + `/dev/kgsl-3d0`，需设备权限；固件由内核负责加载，Mesa 不接管。
- `drm`：MSM DRM 内核 + `/dev/dri/renderD128`（或 card 节点），需要 A512 固件、IOMMU、电源域与 zap shader 正确配合。

## 已知风险

1. `kgsl` 后端来自第三方 fork（非上游维护），来源与许可见 `SOURCE_PROVENANCE.md`，运行尚未验证。
2. 原厂内核对 `GPUMEM_ALLOC_ID`/`GPUMEM_FREE_ID`/`GPUOBJ_INFO` 的实际接受情况待真机确认。
3. KGSL 内存共享路径默认关闭；启用 dmabuf 共享时依赖 dma-heap 或 ION，原厂仅有 `/dev/ion`，需另行适配。
4. 无 GPU 执行验证、无性能数据、无稳定性结论。

## 许可

上游 Mesa 按文件保留各自许可（MIT 为主，另有 SGI-B-2.0、Apache-2.0 等），见 `LICENSES/` 与 `SOURCE_PROVENANCE.md`。本项目脚本与文档为 MIT。分发二进制时必须同时分发对应源码（构建产物已自动打包）。
