def bit_error_rate(original, received):
    min_len = min(len(original), len(received))
    errors = sum(original[i] != received[i] for i in range(min_len))
    return errors / min_len if min_len else 0


def compression_ratio(original, compressed):
    return len(original) / len(compressed)


def code_rate(k, n):
    return k / n if n else 0


def accuracy(original, received):
    min_len = min(len(original), len(received))
    correct = sum(original[i] == received[i] for i in range(min_len))
    return correct / min_len if min_len else 0