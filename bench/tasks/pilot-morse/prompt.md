Implement `to_morse(text)` and `from_morse(code)` in `morse.py`, at the top
level of the project. Use Python and the standard library only.

The functions translate between text and International Morse code, with these
codes for the letters A-Z and the digits 0-9:

A .-    B -...   C -.-.   D -..    E .      F ..-.
G --.    H ....   I ..     J .---   K -.-    L .-..
M --     N -.     O ---    P .--.   Q --.-   R .-.
S ...    T -      U ..-    V ...-   W .--    X -..-
Y -.--   Z --..   0 -----  1 .----  2 ..---  3 ...--
4 ....-  5 .....  6 -....  7 --...  8 ---..  9 ----.

**`to_morse(text)`**

`text` is a string. Letters are converted case-insensitively. The codes of the
letters of one word are separated by a single space, and words by `" / "`
(space, slash, space). Runs of spaces between words collapse to one `/`, and
leading or trailing spaces are dropped: `to_morse("a  b")` gives `".- / -..."`
and `to_morse(" a ")` gives `".-"`. Empty text, or text with no letter (for
example a text of only spaces), gives `""`. A character outside A-Z, a-z, 0-9
and space raises `ValueError`.

**`from_morse(code)`**

`code` is a string. Words are separated by `/`, and the letters of a word by
whitespace; extra whitespace around a token is dropped. A token that is not one
of the 36 codes raises `ValueError`. The result is upper-case with words
separated by one space, and `from_morse(to_morse(text))` equals
`" ".join(text.upper().split())`.

Both functions are pure.
