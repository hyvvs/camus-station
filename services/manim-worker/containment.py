"""Additive Linux seccomp: bind first, then forbid new network sockets.

Docker's default seccomp/capability protections remain in force. This filter
also covers descendants after exec; an unsupported ABI fails closed.
"""
import ctypes
import errno
import os
import platform


class Instruction(ctypes.Structure):
    _fields_ = [("code", ctypes.c_ushort), ("jt", ctypes.c_ubyte),
                ("jf", ctypes.c_ubyte), ("k", ctypes.c_uint)]


class Program(ctypes.Structure):
    _fields_ = [("len", ctypes.c_ushort), ("filter", ctypes.POINTER(Instruction))]


def restrict_process():
    if platform.system() != "Linux" or os.getuid() == 0:
        raise RuntimeError("The render worker requires non-root Linux containment")
    machines = {"x86_64": (0xC000003E, 41, 101, 310, 311),
                "aarch64": (0xC00000B7, 198, 117, 270, 271)}
    try:
        arch, socket_nr, ptrace_nr, readv_nr, writev_nr = machines[platform.machine()]
    except KeyError:
        raise RuntimeError("Unsupported render worker syscall ABI") from None
    # Audit ABI guard also rejects i386 socketcall. Reject x32, which shares
    # the x86-64 audit architecture but has different syscall numbers.
    instructions = [(0x20, 0, 0, 4), (0x15, 1, 0, arch), (0x06, 0, 0, 0x80000000),
                    (0x20, 0, 0, 0), (0x35, 0, 1, 0x40000000), (0x06, 0, 0, 0x80000000)]
    for number in (socket_nr, ptrace_nr, readv_nr, writev_nr, 425):
        instructions += [(0x15, 0, 1, number), (0x06, 0, 0, 0x50000 | errno.EPERM)]
    instructions += [(0x06, 0, 0, 0x7FFF0000)]
    array = (Instruction * len(instructions))(*(Instruction(*row) for row in instructions))
    program = Program(len(array), array)
    libc = ctypes.CDLL(None, use_errno=True)
    # No native imports/threads precede this bootstrap. Do not silently use a
    # per-thread filter if this invariant changes.
    if len(os.listdir("/proc/self/task")) != 1:
        raise RuntimeError("Containment must precede all worker threads")
    for option, value in ((38, 1), (4, 0)):
        if libc.prctl(option, value, 0, 0, 0) != 0:
            raise OSError(ctypes.get_errno(), "Cannot restrict render worker")
    if libc.prctl(22, 2, ctypes.byref(program), 0, 0) != 0:
        raise OSError(ctypes.get_errno(), "Cannot install render worker network filter")
