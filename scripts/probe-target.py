#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Read target node metadata and KGSL properties; never create a node or submit work."""
import ctypes as C
import fcntl
import json
import os
from pathlib import Path
import platform


class DeviceInfo(C.Structure):
    _fields_ = [('device_id', C.c_uint), ('chip_id', C.c_uint),
                ('mmu_enabled', C.c_uint), ('gmem_gpubaseaddr', C.c_ulong),
                ('gpu_id', C.c_uint), ('gmem_sizebytes', C.c_size_t)]


class GetProperty(C.Structure):
    _fields_ = [('type', C.c_uint), ('value', C.c_void_p), ('sizebytes', C.c_size_t)]


def get_property(fd, kind, value):
    request = GetProperty(kind, C.addressof(value), C.sizeof(value))
    code = (3 << 30) | (C.sizeof(request) << 16) | (9 << 8) | 2
    fcntl.ioctl(fd, code, request)
    return value


def main():
    result = {'machine': platform.machine(), 'kernel': platform.release(),
              'nodes': {}, 'kgsl': {}, 'gpu_rendering_tested': False}
    nodes = [Path('/dev/kgsl-3d0'), Path('/dev/ion'), Path('/dev/dma_heap/system')]
    nodes += sorted(Path('/dev/dri').glob('*')) if Path('/dev/dri').exists() else []
    for node in nodes:
        result['nodes'][str(node)] = {'exists': node.exists(),
                                     'read_write_access': os.access(node, os.R_OK | os.W_OK)}
    if C.sizeof(C.c_void_p) != 8:
        result['kgsl']['error'] = 'This probe requires the 64-bit Linux ABI.'
    elif Path('/dev/kgsl-3d0').exists():
        try:
            fd = os.open('/dev/kgsl-3d0', os.O_RDWR | os.O_CLOEXEC)
            try:
                info = get_property(fd, 1, DeviceInfo())
                gpu_id = ((info.chip_id >> 24) & 255) * 100 + ((info.chip_id >> 16) & 255) * 10 + ((info.chip_id >> 8) & 255)
                result['kgsl'].update({'chip_id': hex(info.chip_id), 'derived_gpu_id': gpu_id,
                                       'gmem_sizebytes': info.gmem_sizebytes})
                try:
                    address = get_property(fd, 0x13, C.c_uint64())
                    result['kgsl']['uche_gmem_vaddr_property'] = 'supported'
                    result['kgsl']['uche_gmem_vaddr_nonzero'] = bool(address.value)
                except OSError as error:
                    result['kgsl']['uche_gmem_vaddr_property'] = str(error)
            finally:
                os.close(fd)
        except OSError as error:
            result['kgsl']['error'] = str(error)
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
