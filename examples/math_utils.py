def safe_divide(a, b, default=None):
    """Return a / b. If b is zero, return `default` instead of raising."""
    if b == 0:
        return default
    return a / b


def clamp(value, low, high):
    """Limit value to the range [low, high]. Raise ValueError if low > high."""
    if low > high:
        raise ValueError("low must be <= high")
    return max(low, min(value, high))


def fizzbuzz(n):
    """Return 'Fizz' for multiples of 3, 'Buzz' for multiples of 5,
    'FizzBuzz' for multiples of both, otherwise the number as a string."""
    if n % 15 == 0:
        return "FizzBuzz"
    if n % 3 == 0:
        return "Fizz"
    if n % 5 == 0:
        return "Buzz"
    return str(n)
