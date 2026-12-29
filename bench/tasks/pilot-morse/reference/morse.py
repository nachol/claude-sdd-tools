"""Text and International Morse code."""

_MORSE = {
    "A": ".-", "B": "-...", "C": "-.-.", "D": "-..", "E": ".", "F": "..-.",
    "G": "--.", "H": "....", "I": "..", "J": ".---", "K": "-.-", "L": ".-..",
    "M": "--", "N": "-.", "O": "---", "P": ".--.", "Q": "--.-", "R": ".-.",
    "S": "...", "T": "-", "U": "..-", "V": "...-", "W": ".--", "X": "-..-",
    "Y": "-.--", "Z": "--..",
    "0": "-----", "1": ".----", "2": "..---", "3": "...--", "4": "....-",
    "5": ".....", "6": "-....", "7": "--...", "8": "---..", "9": "----.",
}
_INVERSE = {code: letter for letter, code in _MORSE.items()}


def to_morse(text):
    """Return the International Morse code of `text`.

    Letters are case-insensitive, the codes of one word are separated by one
    space and words by `" / "`. Runs of spaces collapse and leading or trailing
    spaces are dropped. Raises ValueError for a character outside A-Z, a-z, 0-9
    and space.
    """
    if not isinstance(text, str):
        raise ValueError("text must be a string")
    words = []
    for word in text.split(" "):
        if not word:
            continue
        codes = []
        for char in word:
            try:
                codes.append(_MORSE[char.upper()])
            except KeyError:
                raise ValueError("unsupported character: " + char) from None
        words.append(" ".join(codes))
    return " / ".join(words)


def from_morse(code):
    """Return the text of the International Morse `code`.

    Words are separated by `/`, letters of a word by whitespace. The result is
    upper-case, with words separated by one space. Raises ValueError for a token
    that is not one of the 36 codes.
    """
    if not isinstance(code, str):
        raise ValueError("code must be a string")
    words = []
    for group in code.split("/"):
        letters = []
        for token in group.split():
            try:
                letters.append(_INVERSE[token])
            except KeyError:
                raise ValueError("unknown morse token: " + token) from None
        if letters:
            words.append("".join(letters))
    return " ".join(words)
