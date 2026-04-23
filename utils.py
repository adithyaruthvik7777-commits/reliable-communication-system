import cv2
import numpy as np

def text_to_binary(text):
    return ''.join(format(ord(c), '08b') for c in text)


def image_to_binary(path):
    img = cv2.imread(path, 0)
    binary = ''.join(format(pixel, '08b') for row in img for pixel in row)
    return binary, img.shape


def binary_to_image(binary, shape):
    pixels = [int(binary[i:i+8], 2) for i in range(0, len(binary), 8)]
    return np.array(pixels, dtype=np.uint8).reshape(shape)


def video_to_frames(path, num_frames=2):
    cap = cv2.VideoCapture(path)
    frames = []
    count = 0

    while cap.isOpened() and count < num_frames:
        ret, frame = cap.read()
        if not ret:
            break
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        frames.append(gray)
        count += 1

    cap.release()
    return frames