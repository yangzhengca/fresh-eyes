from hmac import compare_digest


def matches(left, right):
    return compare_digest(left, right)
