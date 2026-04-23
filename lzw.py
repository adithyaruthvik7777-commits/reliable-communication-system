# LZW Encoding
def lzw_encode(data):
    dictionary = {chr(i): i for i in range(256)}
    current = ""
    code = 256
    result = []

    for char in data:
        temp = current + char
        if temp in dictionary:
            current = temp
        else:
            result.append(dictionary[current])
            dictionary[temp] = code
            code += 1
            current = char

    if current:
        result.append(dictionary[current])

    return result


# LZW Decoding
def lzw_decode(encoded):
    dictionary = {i: chr(i) for i in range(256)}
    code = 256

    current = chr(encoded[0])
    result = current

    for k in encoded[1:]:
        if k in dictionary:
            entry = dictionary[k]
        elif k == code:
            entry = current + current[0]
        else:
            raise ValueError("Bad compressed k")

        result += entry
        dictionary[code] = current + entry[0]
        code += 1
        current = entry

    return result