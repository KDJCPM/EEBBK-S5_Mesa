# EEBBK-S5_Mesa

面向步步高 S5（`sda660-eebbk-h7000`，Snapdragon 660 / Adreno 512）的 **Mesa 双 profile 构建工程**，编译只在 GitHub Actions 进行。

| profile | 内核接口 | Mesa 来源 | 用途 | 状态 |
| --- | --- | --- | --- | --- |
| `kgsl` | 原厂 `/dev/kgsl-3d0` | `lfdevs/mesa-for-android-container` 固定提交 | 真实 KGSL ioctl + surfaceless EGL/GLES 离屏渲染 | 实验性，未上机 |
| `drm` | 新内核 MSM DRM `/dev/dri` | 上游 `mesa-26.3.1`，不打补丁 | Freedreno MSM + X11/Wayland/GBM/GLX | 需先有可用 MSM DRM 内核 |

两个 profile 都不提供 Adreno 512 的 Vulkan/Turnip（上游明确只支持 generation 6/7/8，A512 为 gen5），也不把 KGSL 伪装成 DRM 节点。

## 固定来源

| 用途 | 仓库 | 版本 | commit |
| --- | --- | --- | --- |
| `drm` & KGSL 参考 | https://gitlab.freedesktop.org/mesa/mesa.git | `mesa-26.3.1` | `fec8830e9c94b1d67f3d8469467d5529fb2978cd` |
| `kgsl` | https://github.com/lfdevs/mesa-for-android-container.git | `27.0.0-devel` | `406c855703729224ee9eb2cbe9334f687167f99d` |
| 构建依赖（drm） | https://gitlab.freedesktop.org/wayland/wayland-protocols.git | `1.49` | `ee78491a237eaff9389a0ccf8680521d074407d3` |
| 构建依赖（drm） | https://gitlab.freedesktop.org/wayland/wayland.git | `1.23.1` | `a9fec8dd65977c57f4039ced34327204d9b9d779` |

`source.lock.json` 记录全部 pin；`fetch-source.py` 只拉取该 commit 并校验 HEAD。Mesa 26.3.1 与 Ubuntu 24.04 提供的 wayland 版本都不满足 `wayland-egl-backend >= 3` 与 `wayland-protocols >= 1.49`，因此 `drm` profile 在 CI 内从固定源码构建这两个依赖。

### 为什么 KGSL 用 fork 而不是给上游打补丁

Mesa 26.3.1 把 EGL 与 gallium DRI 重构成单体加载器，旧的 `*_dri.so` + `loader_extensions` 机制已不存在；早期可用的 KGSL 补丁（针对 fork 的旧基线）无法直接编译进 26.3.1。该 fork 的新版已经把 KGSL winsys 接入当前加载器架构（`pipe_loader` 描述符别名、`/dev/kgsl-3d0` 探测、surfaceless 入口），因此 `kgsl` profile 直接锁定该 fork 提交并不打补丁，`drm` profile 保持上游原样。这是有意的取舍，不是把上游代码假装成支持 KGSL。

## 远程编译

GitHub **Actions → Pinned Mesa A512 ARM64 → Run workflow**。原生 ARM64 托管 runner 上：

1. `static`：校验 pin、profile↔来源映射、Python 语法、workflow 权限与 Action 固定 SHA；
2. `build (kgsl)` / `build (drm)`：拉固定源码 → Meson 配置 → 编译 → 安装到临时前缀 → 校验 AArch64 ELF 与 KMD 标记 → 打包。

`build-ci.py` 要求 `GITHUB_ACTIONS=true`、`RUNNER_ENVIRONMENT=github-hosted`、Linux ARM64，本机只能做静态检查：

```sh
python3 scripts/check-static.py
python3 scripts/check-static.py --source <prepared-tree> --profile kgsl
python3 scripts/build-ci.py --profile kgsl --print-plan
```

### 产物

每个 profile 一个 artifact：运行库（`libEGL`、`libGLESv2`、`libgallium*`；`drm` 另含 `msm_dri.so` 等 megadriver 链接）、`BUILD-INFO.json`、`meson-options.json`、完整对应源码压缩包、依赖源码、许可证、`SHA256SUMS`。

## 设备侧

`kgsl`：

```sh
export MESA_LOADER_DRIVER_OVERRIDE=kgsl
export EGL_PLATFORM=surfaceless
export LD_LIBRARY_PATH=/opt/eebbk-mesa-kgsl/lib
python3 scripts/egl-smoke.py --prefix /opt/eebbk-mesa-kgsl
```

冒烟脚本拒绝 llvmpipe/softpipe 等软件回退，只有 renderer 字符串为 Adreno 512 才算硬件加速成功。详见 [运行说明](docs/RUNTIME.md)。

`drm`：必须先有 probe 成功的 MSM DRM 内核（`/dev/dri`）。

## 未验证边界

- 首次远程编译结果、目标设备动态链接基线；
- 原厂内核是否接受后端使用的全部 KGSL ioctl（`GPU_COMMAND`、`GPUOBJ_IMPORT`、`UCHE_GMEM_VADDR` 已由逆向在原厂 `libgsl` 中确认；`GPUMEM_ALLOC_ID`/`GPUMEM_FREE_ID`/`GPUOBJ_INFO` 待真机验证）；
- GPU 渲染正确性与稳定性；X11/Wayland 仅 `drm` profile 承诺。

原厂固件、镜像与 Qualcomm blob 不在本仓库，也不随产物分发。新增脚本与文档为 MIT；Mesa 源码保留各文件 SPDX 许可，见 `LICENSE`、`LICENSES/`、[来源说明](SOURCE_PROVENANCE.md)。
