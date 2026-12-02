def flatten(nested):
    """Flatten one level of nesting: [[1, 2], [3]] -> [1, 2, 3]."""
    return [item for sub in nested for item in sub]


def moving_average(values, window):
    """Return the simple moving average of `values` for each full window.
    Raise ValueError if window < 1. Return [] if there are fewer values than window."""
    if window < 1:
        raise ValueError("window must be >= 1")
    return [sum(values[i:i + window]) / window for i in range(len(values) - window + 1)]


def chunk(items, size):
    """Split items into consecutive lists of at most `size` elements.
    Raise ValueError if size < 1."""
    if size < 1:
        raise ValueError("size must be >= 1")
    return [items[i:i + size] for i in range(0, len(items), size)]
