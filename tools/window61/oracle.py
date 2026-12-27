"""Finite ADD/SUB reference. Every intermediate is an arbitrary-precision integer."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Format:
    width: int
    fraction: int

    @property
    def sign(self):
        return 1 << (self.width - 1)

    @property
    def unit(self):
        return 1 << self.fraction

    @property
    def infinity(self):
        return self.sign - self.unit

    @property
    def last_exponent(self):
        return (self.infinity >> self.fraction) - 1

    def units(self, bits):
        """Signed count of minimum subnormals, including the implicit normal bit."""
        if not 0 <= bits < 2 * self.sign:
            raise ValueError("outside encoded width")
        magnitude = bits % self.sign
        if magnitude >= self.infinity:
            raise ValueError("nonfinite operand")
        exponent, tail = divmod(magnitude, self.unit)
        count = ((tail + self.unit) << (exponent - 1)) if exponent else tail
        return -count if bits >= self.sign else count

    def evaluate(self, a, b, sub, rm, fs):
        """Return raw result and the helper's FCSR cause mask, before CPU dispatch."""
        if rm not in range(4):
            raise ValueError("unsupported rounding mode")
        x, y = self.units(a), self.units(b)
        total = x - y if sub else x + y
        if total == 0:
            # Preserve the common sign of same-sign zeros. Opposing signs
            # and exact cancellation produce -0 only toward minus infinity.
            left_negative = a >= self.sign
            right_negative = (b >= self.sign) != sub
            negative = left_negative if left_negative == right_negative else rm == 3
            return (self.sign if negative else 0), 0

        negative = total < 0
        sign = self.sign if negative else 0
        outward = rm == (3 if negative else 2)
        magnitude = abs(total)
        if magnitude < self.unit:
            # The helper marks every nonzero tiny arithmetic result U|I,
            # even when exact. Its zero-operand fast path suppresses both.
            flags = 0x3000 if x and y else 0
            if fs:
                magnitude = self.unit if outward else 0
            return sign + magnitude, flags

        # Divide the exact magnitude by the result ULP and round once.
        # The leading bit of q contributes one to the biased exponent.
        # A carry out of q is naturally included in the same sum.
        shift = magnitude.bit_length() - self.fraction - 1
        spacing = 1 << shift
        q, remainder = divmod(magnitude, spacing)
        above = 2 * remainder > spacing
        odd_tie = 2 * remainder == spacing and q % 2 == 1
        if (rm == 0 and (above or odd_tie)) or (outward and remainder):
            q += 1
        encoded = shift * self.unit + q
        if encoded >= self.infinity:
            limit = self.infinity if rm == 0 or outward else self.infinity - 1
            return sign + limit, 0x5000
        return sign + encoded, 0x1000 if remainder else 0


SINGLE = Format(32, 23)
DOUBLE = Format(64, 52)
