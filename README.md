# EEBBK-S5_Mesa

面向步步高 S5（`sda660-eebbk-h7000`，Snapdragon 660 / Adreno 512）的 **Mesa 源码覆盖层与仅 GitHub Actions 编译**工程。

提供两条互不相同的图形路线：

| profile | 内核接口 | 用途 | 状态 |
| --- | --- | --- | --- |
| `kgsl` | 原厂 `/dev/kgsl-3d0` | 真实 KGSL ioctl + surfaceless EGL/GLES 离屏渲染 | 实验性，未编译验证，未上机 |
| `drm` | 新内核 MSM DRM `/dev/dri` | 不打补丁的上游 Mesa Freedreno + X11/Wayland | 需先成功移植 MSM DRM 内核 |

两者都不提供 Adreno 512 的 Vulkan/Turnip 支持，也不会把 KGSL 伪装成 DRM 节点。

## 固定源码

- Mesa 上游：`https://gitlab.freedesktop.org/mesa/mesa.git`
- 版本：`mesa-26.3.1`
- commit：`fec8830e9c94b1d67f3d8469467d5529fb2978cd`
- `SOURCE_DATE_EPOCH`：`1795017369`
- KGSL 来源：`lfdevs/mesa-for-android-container`，commit `98f3d6229d61452cef80f8563af7c56ae599dc14`（其上游基础 `4c1c22e9d1a483b27f2502d9becc213257cfa7c5`）
- Wayland protocols（仅 `drm` profile 构建期依赖）：`1.49`，commit `ee78491a237eaff9389a0ccf8680521d074407d3`

补丁与覆盖文件的 SHA-256 记录在 `patches.sha256` 与 `overlay-files.sha256`；构建脚本在下载后逐字节校验，任何偏差即失败。

## 为什么需要源码覆盖层

Mesa 上游 `meson.options` 明确说明 Gallium Freedreno 不支持 KGSL；稳定版 KGSL 相关代码并不存在于上游。原厂 H7000 内核是 4.4，只提供 KGSL，因此 `kgsl` profile 需要导入第三方 Gallium KGSL 后端（约 19 个文件、985 行），并额外加入安全修复补丁。上游 Turnip 在 `tu_device.cc` 中只接受 generation 6/7/8，Adreno 512 为 generation 5，故两个 profile 都禁用 Vulkan/Turnip/Zink，未作任何 A512 Vulkan 承诺。

`drm` profile 完全不应用补丁，只使用上游 MSM 后端。

## 远程编译（不在本机构建）

GitHub **Actions → Pinned Mesa A512 ARM64 → Run workflow**，或推送修改。构建在原生 ARM64 GitHub 托管 runner 上进行：

1. `static`：校验固定版本、补丁哈希、Python 语法、profile 约束、workflow 权限与 Action 固定 SHA；
2. `build`（matrix：`kgsl`、`drm`）：下载固定 Mesa 源码 → 校验/应用补丁 → Meson 配置 → 编译 → 安装到临时前缀 → 校验 AArch64 ELF 与预期接口 → 打包产物。

`build-ci.py` 会拒绝在非原生 ARM64 GitHub 托管 runner 上执行，因此本机只能做静态分析：

```sh
python3 scripts/check-static.py
python3 scripts/check-static.py --source /path/to/prepared-tree --profile kgsl
python3 scripts/build-ci.py --profile kgsl --print-plan
```

### 产物

每个 profile 一个 artifact，包含：

- 运行库（`libEGL`、`libGLESv2` 及 Mesa 26 将 DRI 紧集成的 `libgallium*`；`drm` profile 还会由 `dril` 生成 `msm_dri.so` 等 megadriver 链接）；
- 完整对应 Mesa 源码、补丁、许可证和依赖版本，便于满足源代码提供义务；
- `BUILD-INFO.json`、`meson-options.json`、`meson-logs/`（失败时）、`SHA256SUMS`。

## 设备侧说明

`kgsl`：

```sh
export MESA_LOADER_DRIVER_OVERRIDE=kgsl
export EGL_PLATFORM=surfaceless
python3 scripts/egl-smoke.py --prefix /opt/eebbk-mesa-kgsl
```

`egl-smoke.py` 会拒绝 llvmpipe/softpipe 等软件回退，只有实际 GPU renderer 字符串与 512 匹配时才算硬件加速成功。

`drm`：需要真正 probe 成功的 MSM DRM 内核，出现 `/dev/dri/card*` 后再使用，详见 `docs/RUNTIME.md`。

## 未验证边界

- 首次 CI 配置/编译结果、目标设备动态链接基线；
- 原厂内核是否接受本后端使用的全部 ioctl（`GPU_COMMAND`、`GPUOBJ_IMPORT`、`UCHE_GMEM_VADDR` 已由逆向确认出现在原厂 `libgsl` 中；`GPUMEM_ALLOC_ID`/`GPUMEM_FREE_ID`/`GPUOBJ_INFO` 仍有待真机确认）；
- GPU 渲染正确性、稳定性、显示互操作（X11/Wayland 仅 `drm` profile 承诺）。

逆向得到的原厂 blob、固件和镜像**不在本仓库内**，也不随构建产物分发。

Mesa 源码按文件保留各自 SPDX 许可；本仓库脚本与文档为 MIT，见 `LICENSE`、`LICENSES/` 与 `SOURCE_PROVENANCE.md`。
