#!/usr/bin/env python3
"""
B 산출물 임시 대체 생성기 (A 전용).

만드는 것:
  weights/conv{1..4}_weight_int8.mem   랜덤 INT8 weight (B 전달 형식과 동일)
  weights/w_bank{0..7}.mem             RTL 뱅크 형식
  weights/requant_M.mem                레이어별 32bit Multiplier
  weights/scales.json                  메타
  test_vectors/input_event.hex         64x64x2 CHW
  test_vectors/conv{1..4}_out.hex      레이어별 INT8 출력 CHW
  test_vectors/heatmap.hex             conv4 출력 (8x8, [Y][X])
  test_vectors/result_xy.txt           argmax 결과

B가 진짜 파일을 주면 이 스크립트를 돌리지 말고
pack_weights.py + integer_golden(B) 결과로 교체하면 된다.
연산 규칙은 spec 9.3 / 9.4 / 9.5 / 14.1 을 그대로 구현한다.
"""
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from npu_spec import LAYERS, NPE, SHIFT, ROUND_ADD, round_away, to_hex8
from pack_weights import pack

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
W_DIR = os.path.join(ROOT, "weights")
T_DIR = os.path.join(ROOT, "test_vectors")
SEED = 20260821


# ---------------------------------------------------------------- 정수 연산
def conv_int(x, w, stride, pad):
    """x:(cin,H,W) int64, w:(cout,cin,k,k) int64 -> (cout,OH,OW) int64 누산"""
    cin, H, W = x.shape
    cout, _, k, _ = w.shape
    OH = (H + 2 * pad - k) // stride + 1
    OW = (W + 2 * pad - k) // stride + 1
    xp = np.pad(x, ((0, 0), (pad, pad), (pad, pad)))
    out = np.zeros((cout, OH, OW), dtype=np.int64)
    for oy in range(OH):
        for ox in range(OW):
            patch = xp[:, oy * stride:oy * stride + k, ox * stride:ox * stride + k]
            out[:, oy, ox] = (w * patch[None, :, :, :]).sum(axis=(1, 2, 3))
    return out


def requant(acc, M, relu):
    """spec 9.4: 부호분리 -> |acc|*M -> +2^23 -> >>24 -> 부호복원 -> ReLU/Clamp"""
    acc = acc.astype(np.int64)
    assert np.abs(acc).max() < (1 << 31), "INT32 accumulator overflow"
    neg = acc < 0
    mag = np.abs(acc)
    assert mag.max() * M < (1 << 63), "64bit product overflow"
    sh = (mag * np.int64(M) + ROUND_ADD) >> SHIFT
    val = np.where(neg, -sh, sh)
    if relu:
        val = np.maximum(val, 0)
    return np.clip(val, -128, 127).astype(np.int64)


def calc_M(acc):
    """per-tensor symmetric calibration: output_scale = max_abs/127 (spec 9.2)"""
    max_abs = int(np.abs(acc).max())
    if max_abs == 0:
        raise ValueError("calibration max_abs == 0 (spec 9.2: 데이터 재확인)")
    real_mult = 127.0 / max_abs
    M = int(round_away(np.array(real_mult * (1 << SHIFT))))
    if not (0 < M <= 0xFFFFFFFF):
        raise ValueError("M=%d 범위 초과 (spec 9.4)" % M)
    return M, real_mult


# ---------------------------------------------------------------- 덤프
def dump_hex(path, arr):
    with open(path, "w") as f:
        f.write("\n".join(to_hex8(v) for v in arr.reshape(-1)) + "\n")


def main():
    rng = np.random.default_rng(SEED)
    os.makedirs(W_DIR, exist_ok=True)
    os.makedirs(T_DIR, exist_ok=True)

    # ---- 입력 이벤트 텐서: 표적 blob + 배경 노이즈, 0~127, CHW
    H = W = 64
    yy, xx = np.mgrid[0:H, 0:W]
    tgt_y, tgt_x = 20, 44                       # 표적 위치 -> cell (2,5) 기대
    blob = np.exp(-(((yy - tgt_y) ** 2 + (xx - tgt_x) ** 2) / (2 * 4.0 ** 2)))
    ev = np.zeros((2, H, W), dtype=np.int64)
    ev[0] = np.clip(np.floor(blob * 110 + rng.integers(0, 6, (H, W))), 0, 127)
    ev[1] = np.clip(np.floor(blob * 70 + rng.integers(0, 6, (H, W))), 0, 127)
    dump_hex(os.path.join(T_DIR, "input_event.hex"), ev)

    meta = {"model_version": "model_v01_dummy", "weight_version": "weight_v01_dummy",
            "golden_version": "golden_v01_dummy", "tensor_order": "CHW",
            "shift": SHIFT, "layers": {}}
    Ms = []
    x = ev
    for (name, cin, cout, k, stride, pad, ihw, ohw, relu) in LAYERS:
        w = rng.integers(-127, 128, size=(cout, cin, k, k)).astype(np.int64)
        # B 전달 형식 그대로 OIHW 덤프
        dump_hex(os.path.join(W_DIR, "%s_weight_int8.mem" % name), w)

        assert x.shape == (cin, ihw, ihw), "%s 입력 shape 불일치 %s" % (name, x.shape)
        acc = conv_int(x, w, stride, pad)
        assert acc.shape == (cout, ohw, ohw), "%s 출력 shape 불일치 %s" % (name, acc.shape)

        M, rm = calc_M(acc)
        Ms.append(M)
        y = requant(acc, M, relu)
        dump_hex(os.path.join(T_DIR, "%s_out.hex" % name), y)

        meta["layers"][name] = {
            "cin": cin, "cout": cout, "k": k, "stride": stride, "pad": pad,
            "in_hw": ihw, "out_hw": ohw, "relu": relu,
            "acc_max_abs": int(np.abs(acc).max()),
            "real_multiplier": rm, "multiplier": M, "shift": SHIFT,
            "clamp": [0, 127] if relu else [-128, 127],
        }
        x = y

    # requant_M.mem : 레이어당 1줄, 32bit hex
    with open(os.path.join(W_DIR, "requant_M.mem"), "w") as f:
        f.write("\n".join("%08X" % m for m in Ms) + "\n")

    # heatmap + argmax (spec 14.1: index [Y][X], first-max wins, target = cell*8+4)
    hm = x[0]                                   # (8,8) signed int8
    dump_hex(os.path.join(T_DIR, "heatmap.hex"), hm)
    flat = hm.reshape(-1)
    idx = int(np.argmax(flat))                  # numpy argmax = 첫 최대값 = raster first
    hy, hx = idx // 8, idx % 8
    tx, ty = hx * 8 + 4, hy * 8 + 4
    score = int(flat[idx])
    with open(os.path.join(T_DIR, "result_xy.txt"), "w") as f:
        f.write("heatmap_x %d\nheatmap_y %d\ntarget_x %d\ntarget_y %d\n"
                "target_score %d\n" % (hx, hy, tx, ty, score))
    meta["result"] = {"heatmap_x": hx, "heatmap_y": hy,
                      "target_x": tx, "target_y": ty, "target_score": score}

    with open(os.path.join(W_DIR, "scales.json"), "w") as f:
        json.dump(meta, f, indent=2)

    pack(W_DIR)

    print("[gen_dummy] 완료")
    for n, m in zip([l[0] for l in LAYERS], Ms):
        print("   %s  M=%d (0x%08X)  acc_max=%d"
              % (n, m, m, meta["layers"][n]["acc_max_abs"]))
    print("   target cell=(%d,%d) -> (x,y)=(%d,%d) score=%d" % (hx, hy, tx, ty, score))


if __name__ == "__main__":
    main()
