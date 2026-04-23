import random

def bsc_channel(data, p):
    return ''.join(
        '1' if (bit == '0' and random.random() < p)
        else '0' if (bit == '1' and random.random() < p)
        else bit
        for bit in data
    )