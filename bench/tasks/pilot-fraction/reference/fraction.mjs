// Reduce a fraction to its lowest terms.

function gcd(a, b) {
  while (b !== 0) {
    const rest = a % b;
    a = b;
    b = rest;
  }
  return a;
}

export function reduceFraction(numerator, denominator) {
  if (!Number.isInteger(numerator) || !Number.isInteger(denominator)) {
    throw new RangeError('both arguments must be integers');
  }
  if (denominator === 0) {
    throw new RangeError('the denominator must not be zero');
  }
  if (numerator === 0) {
    return [0, 1];
  }
  const factor = gcd(Math.abs(numerator), Math.abs(denominator));
  let reducedNumerator = numerator / factor;
  let reducedDenominator = denominator / factor;
  if (reducedDenominator < 0) {
    reducedNumerator = -reducedNumerator;
    reducedDenominator = -reducedDenominator;
  }
  return [reducedNumerator, reducedDenominator];
}
