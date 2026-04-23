# ===== HAMMING (7,4) =====
def encode_hamming(data):
    encoded = ""
    for i in range(0, len(data), 4):
        d = data[i:i+4].ljust(4, '0')
        d1, d2, d3, d4 = map(int, d)

        p1 = d1 ^ d2 ^ d4
        p2 = d1 ^ d3 ^ d4
        p3 = d2 ^ d3 ^ d4

        encoded += f"{p1}{p2}{d1}{p3}{d2}{d3}{d4}"
    return encoded


def decode_hamming(data):
    decoded = ""
    for i in range(0, len(data), 7):
        block = list(map(int, data[i:i+7]))
        if len(block) < 7:
            continue

        p1, p2, d1, p3, d2, d3, d4 = block

        c1 = p1 ^ d1 ^ d2 ^ d4
        c2 = p2 ^ d1 ^ d3 ^ d4
        c3 = p3 ^ d2 ^ d3 ^ d4

        error_pos = c1*1 + c2*2 + c3*4

        if error_pos:
            block[error_pos-1] ^= 1

        decoded += f"{block[2]}{block[4]}{block[5]}{block[6]}"
    return decoded


# ===== REPETITION CODE =====
def encode_repetition(data, n=3):
    return ''.join(bit * n for bit in data)


def decode_repetition(data, n=3):
    decoded = ""
    for i in range(0, len(data), n):
        block = data[i:i+n]
        if len(block) < n:
            continue
        decoded += '1' if block.count('1') > block.count('0') else '0'
    return decoded