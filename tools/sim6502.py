"""Run MANDEL.BIN on a simulated 6502 (py65) without any Apple ROMs.

The renderer only touches RAM, the hi-res page and the keyboard register
($C000, which reads as 0 here, so a render is never interrupted). That is
enough to run it exactly as FRACTAL.BAS would and to inspect the screen
memory it leaves behind.
"""

from __future__ import annotations

from py65.devices.mpu6502 import MPU

from fractal_ref import ML_BASE, PARAMS, to_q12, to_q20, view_params

RETURN_TRAP = 0xFF00  # RTS lands here; we stop when PC reaches it


def _poke24(mem, addr, v):
    mem[addr], mem[addr + 1], mem[addr + 2] = v & 0xFF, (v >> 8) & 0xFF, v >> 16


def _poke16(mem, addr, v):
    mem[addr], mem[addr + 1] = v & 0xFF, v >> 8


def run_render(binary: bytes, cx, cy, width, maxit, scheme=1, julia=None,
               max_cycles=2_000_000_000):
    """POKE the parameters like FRACTAL.BAS does, then CALL 24576.

    Returns (hires_page_bytes, total_iterations, cycles).
    """
    mpu = MPU()
    mem = bytearray(65536)
    mem[ML_BASE:ML_BASE + len(binary)] = binary
    xl, yt, dx, dy = view_params(cx, cy, width)
    _poke24(mem, PARAMS["x0"], to_q20(xl))
    _poke24(mem, PARAMS["y0"], to_q20(yt))
    _poke24(mem, PARAMS["dx"], to_q20(dx))
    _poke24(mem, PARAMS["dy"], to_q20(dy))
    mem[PARAMS["maxit"]] = maxit
    mem[PARAMS["mode"]] = 1 if julia else 0
    if julia:
        _poke16(mem, PARAMS["jr"], to_q12(julia[0]))
        _poke16(mem, PARAMS["ji"], to_q12(julia[1]))
    mem[PARAMS["scheme"]] = scheme
    for i in range(0x2000, 0x4000):  # garbage on screen, like a real boot
        mem[i] = (i * 7) & 0xFF
    mpu.memory = mem

    # Fake the JSR that CALL does: push RETURN_TRAP-1 and jump in.
    ret = RETURN_TRAP - 1
    mpu.sp = 0xFF
    mem[0x1FF], mem[0x1FE] = ret >> 8, ret & 0xFF
    mpu.sp = 0xFD
    mpu.pc = ML_BASE
    start = mpu.processorCycles
    while mpu.pc != RETURN_TRAP:
        mpu.step()
        if mpu.processorCycles - start > max_cycles:
            raise RuntimeError("renderer did not return")
    it = PARAMS["iters"]
    iters = mem[it] | mem[it + 1] << 8 | mem[it + 2] << 16
    return bytes(mem[0x2000:0x4000]), iters, mpu.processorCycles - start
