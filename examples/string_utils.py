def is_palindrome(text):
    """Return True if text reads the same forwards and backwards,
    ignoring case, spaces and punctuation. Empty string counts as a palindrome."""
    cleaned = [c.lower() for c in text if c.isalnum()]
    return cleaned == cleaned[::-1]


def word_count(text):
    """Return the number of whitespace-separated words in text."""
    return len(text.split())


def truncate(text, max_len):
    """Shorten text to at most max_len characters, ending with '...' if cut.
    max_len must be at least 3, otherwise raise ValueError."""
    if max_len < 3:
        raise ValueError("max_len must be >= 3")
    if len(text) <= max_len:
        return text
    return text[: max_len - 3] + "..."
