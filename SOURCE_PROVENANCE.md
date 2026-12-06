# 来源与归属

## 一、本项目自行编写的内容

以下内容为本次移植编写，采用 MIT 许可（见 `LICENSE`）：

- `scripts/*.py` 构建、校验、探测脚本；
- `.github/workflows/build.yml`；
- `README.md`、`SOURCE_PROVENANCE.md`、`docs/`；
- `patches/0002-kgsl-safety.patch` 中标注为静态审查修复的改动（其中合并提交生命周期修复来自下述第三方，按其原始许可）。

## 二、Mesa 上游固定源码

| 项目 | 值 |
| --- | --- |
| 仓库 | https://gitlab.freedesktop.org/mesa/mesa.git |
| tag | `mesa-26.3.1` |
| commit | `fec8830e9c94b1d67f3d8469467d5529fb2978cd` |
| 发布日 | 2026-11-18 |
| SOURCE_DATE_EPOCH | `1795017369` |

Mesa 是包含多个组件的发行版，**不同文件适用不同许可证**，包括 MIT、SGI-B-2.0、Apache-2.0 等。构建不会修改或重新授权这些文件，产物中附带完整对应源码与 `LICENSES/` 全文，并保留每个文件的 SPDX 标识与版权声明。参考上游 `docs/license.rst`。

## 三、导入的 Gallium KGSL 后端

| 项目 | 值 |
| --- | --- |
| 仓库 | https://github.com/lfdevs/mesa-for-android-container |
| 分支 | `dev/adreno-main` |
| 导入 commit | `98f3d6229d61452cef80f8563af7c56ae599dc14` |
| 该 fork 的官方 Mesa 基础 | `4c1c22e9d1a483b27f2502d9becc213257cfa7c5` |
| 原始实现 | Lucas Fryzek、xMeM、Robert Kirkman 及贡献者 |

抽取范围：`src/freedreno/drm/kgsl/` 的 KGSL 后端核心，以及 surfaceless EGL 的显式 `kgsl` 选择入口与 `freedreno-kmds=kgsl` 构建接通。**排除**：Turnip、Zink、视频、新 GPU 与显示服务器补丁。

导入以补丁形式（`patches/0001-freedreno-kgsl-core-import.patch`）施加到固定上游，便于审计；补丁头部注明来源与排除范围。导入文件保留其原始内容与许可条件（该 fork 属 Mesa 派生发行，按 Mesa 各文件许可处理）。

## 四、合并提交生命周期修复

| 项目 | 值 |
| --- | --- |
| 作者 | KiralyCraft |
| commit | `91f7e8c6f03e10446f6435ba23b5803fd4fef228` |
| 来源 | lfdevs/mesa-for-android-container |

用于在 `IOCTL_KGSL_GPU_COMMAND` 合并提交期间保持 submit 生命周期，避免过早释放。其归属在 `patches/0002-kgsl-safety.patch` 头部保留。

## 五、构建期依赖

| 依赖 | 版本/commit | 说明 |
| --- | --- | --- |
| wayland-protocols | `1.49` / `ee78491a237eaff9389a0ccf8680521d074407d3` | 仅 `drm` profile；Mesa 26.3.1 要求 ≥1.49，Ubuntu 24.04 自带版本不足 |
| meson | 1.7.2 | Actions 中经 pip 固定 |
| Mako | 1.3.10 | 同上 |
| PyYAML | 6.0.2 | 同上 |
| packaging | 25.0 | 同上 |

系统依赖（Ubuntu 24.04 ARM64）版本记录在产物 `BUILD-INFO.json` 的 `packages` 字段；runner 镜像与 apt 仓库并非逐字节可复现，故本项目只承诺源码、补丁、构建脚本与选项的确定性。

## 六、明确不包含

- 步步高原厂固件、vendor/system 镜像、`libgsl`/Adreno 用户态 blob、`a512_zap.mdt` 等 Qualcomm 文件；
- 任何 Qualcomm 私有头文件或 SDK；KGSL ioctl 结构依据公开 UAPI（Linux `msm_kgsl.h`）与对自有设备固件的静态分析；
- Turnip 对 Adreno 512 的支持（上游明确无计划）。
