# 来源与归属

## 一、本项目自行编写的内容

`scripts/*.py`、`.github/workflows/build.yml`、`README.md`、`SOURCE_PROVENANCE.md`、`docs/` 采用 MIT（见 `LICENSE`）。

## 二、`drm` profile：上游 Mesa

| 项目 | 值 |
| --- | --- |
| 仓库 | https://gitlab.freedesktop.org/mesa/mesa.git |
| tag | `mesa-26.3.1` |
| commit | `fec8830e9c94b1d67f3d8469467d5529fb2978cd` |
| SOURCE_DATE_EPOCH | `1795017369` |

不应用任何补丁。Mesa 是包含多个组件的发行版，**不同文件适用不同许可证**（MIT 为主，另有 SGI-B-2.0、Apache-2.0 等）。构建保留每个文件的 SPDX 标识与版权声明，产物附带完整对应源码和 `LICENSES/` 全文。

## 三、`kgsl` profile：第三方 Mesa fork

| 项目 | 值 |
| --- | --- |
| 仓库 | https://github.com/lfdevs/mesa-for-android-container |
| 分支 | `dev/adreno-main` |
| commit | `406c855703729224ee9eb2cbe9334f687167f99d`（2026-12-04） |
| 项目版本 | Mesa `27.0.0-devel` |
| 原始 KGSL 实现 | Lucas Fryzek、xMeM、Robert Kirkman 及贡献者 |
| 合并提交生命周期修复 | KiralyCraft，`91f7e8c6f03e10446f6435ba23b5803fd4fef228` |

该 fork 派生自 Mesa，KGSL 相关文件按其原始许可（Mesa 各文件 SPDX）分发；本仓库只锁定 commit、不做修改，因此不额外声明再许可。

**为什么不打补丁**：上游 Mesa 26.3.1 重写了 EGL/DRI 加载机制（去掉 `*_dri.so` + `loader_extensions`，改为单体 `libgallium_dri` 由 `libEGL` 直接链接），早期 KGSL 补丁无法在该机制下工作。该 fork 的当前提交已按新机制集成 KGSL（`pipe_loader` 描述符别名、`/dev/kgsl-3d0` 探测、surfaceless 入口），故直接固定其提交；`drm` profile 仍用未修改的上游发行版。

## 四、构建期依赖（仅 `drm` profile）

| 依赖 | 版本 | commit | 原因 |
| --- | --- | --- | --- |
| wayland-protocols | 1.49 | `ee78491a237eaff9389a0ccf8680521d074407d3` | Mesa 26.3.1 要求 ≥ 1.49 |
| wayland | 1.23.1 | `a9fec8dd65977c57f4039ced34327204d9b9d779` | 提供 `wayland-egl-backend >= 3`，Ubuntu 24.04 不满足 |

两者均在 CI 内从固定源码构建并安装到临时前缀，源码随产物打包。

Mesa 构建工具：meson 1.7.2、Mako 1.3.10、PyYAML 6.0.2、packaging 25.0（pip 固定）。系统包版本记录在产物 `BUILD-INFO.json`。

## 五、明确不包含

- 步步高原厂固件、vendor/system 镜像、`libgsl`/Adreno 用户态 blob、`a512_zap.mdt` 等 Qualcomm 文件；
- Qualcomm 私有头文件或 SDK；KGSL ioctl 语义依据公开 UAPI（Linux `msm_kgsl.h`）与对自有设备的静态分析；
- Turnip 对 Adreno 512 的支持（上游明确无计划，两个 profile 均关闭 Vulkan）。
