import matplotlib.pyplot as plt
import cv2
import numpy as np
import os
import random

from source_coding import huffman_encode, huffman_decode
from channel_coding import (
    encode_hamming, decode_hamming,
    encode_repetition, decode_repetition
)
from channel import bsc_channel
from metrics import bit_error_rate, compression_ratio, code_rate, accuracy
from utils import text_to_binary, image_to_binary, binary_to_image, video_to_frames
from lzw import lzw_encode, lzw_decode


# ================= TEXT =================
print("===== TEXT TRANSMISSION =====")

text = input("Enter text: ").strip() or "Default Message"
binary = text_to_binary(text)

# Huffman
huff_encoded, tree = huffman_encode(text)

# LZW
lzw_encoded = lzw_encode(text)
lzw_decoded = lzw_decode(lzw_encoded)

# Approx LZW bit size (12 bits/code)
lzw_bits = len(lzw_encoded) * 12

noise_levels = [0.01, 0.05, 0.1, 0.2]

bers_uncoded, bers_hamming, bers_rep = [], [], []

for p in noise_levels:

    # Uncoded
    noisy = bsc_channel(huff_encoded, p)
    decoded = huffman_decode(noisy, tree)
    bers_uncoded.append(bit_error_rate(binary, text_to_binary(decoded)))

    # Hamming
    h_enc = encode_hamming(huff_encoded)
    noisy = bsc_channel(h_enc, p)
    decoded_h = decode_hamming(noisy)
    decoded_h = huffman_decode(decoded_h, tree)
    bers_hamming.append(bit_error_rate(binary, text_to_binary(decoded_h)))

    # Repetition
    r_enc = encode_repetition(huff_encoded)
    noisy = bsc_channel(r_enc, p)
    decoded_r = decode_repetition(noisy)
    decoded_r = huffman_decode(decoded_r, tree)
    bers_rep.append(bit_error_rate(binary, text_to_binary(decoded_r)))


# ===== METRICS =====
print("\nCompression Ratio (Huffman):", compression_ratio(binary, huff_encoded))
print("Compression Ratio (LZW):", len(binary) / lzw_bits)

print("Code Rate (Hamming):", code_rate(len(huff_encoded), len(encode_hamming(huff_encoded))))
print("Accuracy:", accuracy(binary, text_to_binary(decoded_h)))


# ===== RANDOM BINARY SOURCE =====
print("\n===== RANDOM BINARY SOURCE =====")
random_bits = ''.join(random.choice('01') for _ in range(64))
print("Random Source:", random_bits)


# ================= IMAGE =================
print("\n===== IMAGE TRANSMISSION =====")

img_path = "input_image.jpg"

if os.path.exists(img_path):
    original = cv2.imread(img_path, 0)

    img_binary, shape = image_to_binary(img_path)

    img_string = ''.join(chr(int(img_binary[i:i+8], 2))
                         for i in range(0, len(img_binary), 8))

    encoded_img, tree_img = huffman_encode(img_string)
    ch_encoded = encode_hamming(encoded_img)

    noisy = bsc_channel(ch_encoded, 0.1)
    decoded = decode_hamming(noisy)
    recovered = huffman_decode(decoded, tree_img)

    recovered_binary = ''.join(format(ord(c), '08b') for c in recovered)

    reconstructed = binary_to_image(recovered_binary[:len(img_binary)], shape)

    display_original = cv2.resize(original, (400, 400))
    display_reconstructed = cv2.resize(reconstructed, (400, 400))

    cv2.imshow("Original Image", display_original)
    cv2.imshow("Reconstructed Image", display_reconstructed)

    print("Press any key in image window...")
    cv2.waitKey(0)
    cv2.destroyAllWindows()

else:
    print("❌ Image not found:", img_path)


# ================= VIDEO =================
print("\n===== VIDEO TRANSMISSION =====")

video_path = "input_video.mp4"

if os.path.exists(video_path):
    frames = video_to_frames(video_path, 2)

    for i, frame in enumerate(frames):

        frame = cv2.resize(frame, (64, 64))

        print(f"Processing Frame {i+1}")

        frame_binary = ''.join(format(pixel, '08b') for row in frame for pixel in row)

        frame_string = ''.join(chr(int(frame_binary[j:j+8], 2))
                               for j in range(0, len(frame_binary), 8))

        encoded_frame, tree_frame = huffman_encode(frame_string)
        ch_encoded = encode_hamming(encoded_frame)

        noisy = bsc_channel(ch_encoded, 0.1)
        decoded = decode_hamming(noisy)
        recovered = huffman_decode(decoded, tree_frame)

        recovered_binary = ''.join(format(ord(c), '08b') for c in recovered)

        pixels = []
        for j in range(0, len(recovered_binary), 8):
            byte = recovered_binary[j:j+8]
            if len(byte) == 8:
                pixels.append(int(byte, 2))

        size = frame.shape[0] * frame.shape[1]
        pixels = pixels[:size]

        if len(pixels) < size:
            pixels += [0] * (size - len(pixels))

        reconstructed = np.array(pixels, dtype=np.uint8).reshape(frame.shape)

        display_original = cv2.resize(frame, (400, 400), interpolation=cv2.INTER_NEAREST)
        display_reconstructed = cv2.resize(reconstructed, (400, 400), interpolation=cv2.INTER_NEAREST)

        cv2.imshow(f"Frame {i+1}", display_original)
        cv2.imshow(f"Reconstructed {i+1}", display_reconstructed)

        print("Press key for next frame...")
        cv2.waitKey(0)

    cv2.destroyAllWindows()

else:
    print("❌ Video not found:", video_path)


# ================= BER GRAPH =================
print("\n===== BER GRAPH =====")

plt.plot(noise_levels, bers_uncoded, label="Uncoded")
plt.plot(noise_levels, bers_hamming, label="Hamming")
plt.plot(noise_levels, bers_rep, label="Repetition")

plt.xlabel("Noise Probability")
plt.ylabel("BER")
plt.title("Coded vs Uncoded Comparison")
plt.legend()
plt.grid()
plt.show()


# ================= COMPRESSION GRAPH =================
print("\n===== COMPRESSION GRAPH =====")

labels = ["Huffman", "LZW"]
ratios = [
    compression_ratio(binary, huff_encoded),
    len(binary) / lzw_bits
]

plt.bar(labels, ratios)
plt.ylabel("Compression Ratio")
plt.title("Compression Comparison")
plt.show()