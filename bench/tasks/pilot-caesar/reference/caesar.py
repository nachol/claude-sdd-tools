"""Caesar cipher over the letters of the alphabet."""


def caesar(text, shift):
    """Return `text` with every letter shifted `shift` positions in the alphabet.

    A letter is a character of A-Z or a-z, and its case is kept; any other
    character is copied as it is. Raises ValueError when `text` is not a string
    or `shift` is not an int (a bool or a float does not count).
    """
    if not isinstance(text, str):
        raise ValueError("text must be a string")
    if not isinstance(shift, int) or isinstance(shift, bool):
        raise ValueError("shift must be an int")
    out = []
    for char in text:
        code = ord(char)
        if 97 <= code <= 122:
            out.append(chr(97 + (code - 97 + shift) % 26))
        elif 65 <= code <= 90:
            out.append(chr(65 + (code - 65 + shift) % 26))
        else:
            out.append(char)
    return "".join(out)
