# 在 H7000 上运行

以下步骤仅在设备已具备可用的原厂内核（KGSL）或已成功移植的 MSM DRM 内核时，才可能产生图形输出。**尚未在真机验证。**

## 一、准备

1. 确认设备节点：

   ```sh
   ls -l /dev/kgsl-3d0      # 原厂 KGSL 路线
   ls -l /dev/dri           # 新内核 MSM DRM 路线
   ```

   两者是不同内核接口。KGSL 设备上不会有 `/dev/dri`；`/dev/dri` 只可能来自 MSM DRM 驱动成功 probe。

2. 展开 artifact 到可选前缀（示例 `/opt/eebbk-mesa-kgsl`）：

   ```sh
   tar -xzf mesa-26.3.1-aarch64-kgsl-runtime.tar.gz -C /
   ```

3. 设备需具备 glibc 运行环境（例如 chroot/容器/自建 rootfs）；原厂 Android 的 Bionic 用户态不能直接加载这些库。

## 二、KGSL surfaceless（离屏渲染）

```sh
export MESA_LOADER_DRIVER_OVERRIDE=kgsl
export EGL_PLATFORM=surfaceless
export LD_LIBRARY_PATH=/opt/eebbk-mesa-kgsl/lib
```

冒烟测试（会拒绝 llvmpipe/softpipe，只有真实 GPU renderer 才算通过）：

```sh
python3 scripts/egl-smoke.py --prefix /opt/eebbk-mesa-kgsl
```

观察点：

- `dmesg` 中 KGSL 是否有 `IOCTL_KGSL_GPU_COMMAND`/分配失败、GPU fault、hang；
- 渲染字符串是否包含 Adreno 512；
- 进程退出码与返回的像素校验值。

常见失败：权限（需对 `/dev/kgsl-3d0` 有读写）、内核 KGSL 版本过旧缺少所需 ioctl、原厂内核对 GPU 处于强制 secure 模式而未放行。

## 三、MSM DRM（X11/Wayland/GLX/GBM）

前提：内核为 `EEBBK-S5_Kernel` 的 `-drm` 设备树配置且 GPU/显示 probe 成功。

```sh
ls -l /dev/dri
export LD_LIBRARY_PATH=/opt/eebbk-mesa-drm/lib
export MESA_LOADER_DRIVER_OVERRIDE=msm
```

Mesa 26 将 gallium DRI 紧集成进 `libEGL`，无需设置 `LIBGL_DRIVERS_PATH`；`drm` profile 额外生成的 `msm_dri.so` 供 GLX/GBM 路径使用。

验证：

```sh
eglinfo -B            # 若已有
glxinfo -B            # X11
weston --backend=drm  # Wayland 合成器
```

如果 `/dev/dri` 不存在，说明是内核问题（DRM/IOMMU/固件/电源域），与 Mesa 无关；不要用 `mknod` 伪造。

## 四、调试

- `FD_MESA_DEBUG=sysmem`：绕过 tiling，排除 GMEM 问题。
- `MESA_DEBUG=1`、`EGL_LOG_LEVEL=debug`：加载与配置诊断。
- `dmesg | grep -i -E 'kgsl|adreno|msm|iommu'`。
- GPU hang/fault 时从 `/sys/class/drm/*/device/` 与内核 devcoredump 收集证据。

## 五、证据回收

运行 `scripts/probe-target.py` 与本项目内核仓库的 `tools/collect-device.sh`，保留：

- `uname -a`、`/proc/config.gz`；
- `/dev/dri`、`/dev/kgsl-3d0` 节点；
- `dmesg` 早期串口日志；
- EGL/GLES renderer 字符串与冒烟测试输出。

只有同时满足「节点存在 + 非软件 renderer + 渲染结果正确」，才能报告 GPU 加速成功。
