#!/usr/bin/env python3
"""xwd -> png 변환. 이 PC 에는 ImageMagick / netpbm / PIL 이 없어서 직접 만든다.

xsim GUI 를 Xvfb 에 띄우고 xwd 로 화면을 뜬 뒤 이걸로 png 로 바꾼다.
표준 라이브러리 + numpy 만 쓴다.

  python3 tools/xwd2png.py in.xwd out.png                 그대로
  python3 tools/xwd2png.py in.xwd out.png --autocrop      단색 테두리 제거
  python3 tools/xwd2png.py in.xwd out.png --crop X,Y,W,H  직접 자르기

XWD 는 X Window Dump 포맷(version 7). 헤더가 32bit big-endian 배열이고
그 뒤에 창 이름, 컬러맵, 픽셀 데이터가 붙는다.
"""
import sys
import zlib
import struct
import numpy as np

HDR_FIELDS = 25  # version 7 헤더의 uint32 개수


def read_xwd(path):
    raw = open(path, "rb").read()
    h = struct.unpack(">%dI" % HDR_FIELDS, raw[:HDR_FIELDS * 4])
    (hdr_size, version, pix_format, depth, width, height, xoffset,
     byte_order, bitmap_unit, bitmap_bit_order, bitmap_pad, bpp,
     bytes_per_line, visual_class, red_mask, green_mask, blue_mask,
     bits_per_rgb, cmap_entries, ncolors) = h[:20]

    if version != 7:
        raise SystemExit("XWD version %d 은 지원 안 한다 (7 만)" % version)
    if pix_format != 2:
        raise SystemExit("ZPixmap 이 아니다 (format=%d)" % pix_format)
    if bpp not in (24, 32):
        raise SystemExit("bits_per_pixel %d 은 지원 안 한다" % bpp)

    # 헤더 + 창이름 다음에 컬러맵(엔트리당 12 byte), 그 다음이 픽셀
    off = hdr_size + ncolors * 12
    need = bytes_per_line * height
    buf = raw[off:off + need]
    if len(buf) < need:
        raise SystemExit("픽셀 데이터가 모자란다 (%d < %d)" % (len(buf), need))

    nbytes = bpp // 8
    arr = np.frombuffer(buf, dtype=np.uint8).reshape(height, bytes_per_line)
    arr = arr[:, :width * nbytes].reshape(height, width, nbytes)

    # 마스크로 채널을 뽑는다. LSBFirst(0) 면 바이트 순서가 뒤집혀 있다.
    px = np.zeros((height, width), dtype=np.uint32)
    for i in range(nbytes):
        shift = (i * 8) if byte_order == 0 else ((nbytes - 1 - i) * 8)
        px |= arr[:, :, i].astype(np.uint32) << shift

    def chan(mask):
        if mask == 0:
            return np.zeros((height, width), dtype=np.uint8)
        shift = (int(mask) & -int(mask)).bit_length() - 1
        m = int(mask) >> shift
        v = (px >> shift) & m
        if m != 255:                      # 8bit 로 정규화
            v = (v * 255) // m
        return v.astype(np.uint8)

    return np.dstack([chan(red_mask), chan(green_mask), chan(blue_mask)])


def cropwin(img, pad=0):
    """검은 바탕(WM 없는 X root) 위에 놓인 창만 잘라낸다.

    autocrop 은 좌상단 픽셀을 배경으로 보는데, 창이 (0,0) 에 붙어 있으면
    좌상단이 곧 창이라 아무것도 못 자른다. 여기서는 '거의 검정' 을 배경으로 본다.
    """
    h, w, _ = img.shape
    lum = img.astype(np.uint16).sum(axis=2) // 3
    live = lum > 8
    rows = np.where(live.any(axis=1))[0]
    cols = np.where(live.any(axis=0))[0]
    if rows.size == 0 or cols.size == 0:
        return img
    y0, y1 = max(0, rows[0] - pad), min(h, rows[-1] + 1 + pad)
    x0, x1 = max(0, cols[0] - pad), min(w, cols[-1] + 1 + pad)
    return img[y0:y1, x0:x1]


def autocrop(img, pad=4):
    """테두리의 단색 영역을 잘라낸다. 창이 화면보다 작을 때 여백을 없앤다."""
    h, w, _ = img.shape
    bg = img[0, 0]
    diff = np.any(img != bg, axis=2)
    rows = np.where(diff.any(axis=1))[0]
    cols = np.where(diff.any(axis=0))[0]
    if rows.size == 0 or cols.size == 0:
        return img                        # 화면이 통째로 단색이면 그대로
    y0, y1 = max(0, rows[0] - pad), min(h, rows[-1] + 1 + pad)
    x0, x1 = max(0, cols[0] - pad), min(w, cols[-1] + 1 + pad)
    return img[y0:y1, x0:x1]


def write_png(img, path):
    h, w, _ = img.shape
    # 각 스캔라인 앞에 filter type 0 을 붙인다
    raw = np.concatenate(
        [np.zeros((h, 1), dtype=np.uint8), img.reshape(h, w * 3)], axis=1
    ).tobytes()

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    open(path, "wb").write(png)
    return w, h


def main():
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    src, dst = sys.argv[1], sys.argv[2]
    img = read_xwd(src)

    # GUI 가 다 그려졌는지 판정용. "폭 높이 색수 어두운픽셀%" 를 찍고 끝낸다.
    #   색 개수만 보면 Vivado 스플래시(그라데이션 그림)에 속고,
    #   크기만 보면 밝은 시작 화면(Quick Start)에 속는다.
    #   파형창은 파형 영역이 검은 바탕이라 어두운 픽셀 비율로 갈린다.
    if "--probe" in sys.argv:
        c = autocrop(img, pad=0)
        flat = c.reshape(-1, 3).astype(np.uint32)
        packed = (flat[:, 0] << 16) | (flat[:, 1] << 8) | flat[:, 2]
        lum = c.astype(np.uint16).sum(axis=2) // 3
        dark = int(100 * (lum < 60).sum() / lum.size)
        print("%d %d %d %d" % (c.shape[1], c.shape[0],
                               len(np.unique(packed)), dark))
        return

    if "--crop" in sys.argv:
        x, y, w, h = (int(v) for v in
                      sys.argv[sys.argv.index("--crop") + 1].split(","))
        img = img[y:y + h, x:x + w]
    if "--cropwin" in sys.argv:
        img = cropwin(img)
    if "--autocrop" in sys.argv:
        img = autocrop(img)

    w, h = write_png(img, dst)
    print("%s  %dx%d" % (dst, w, h))


if __name__ == "__main__":
    main()
