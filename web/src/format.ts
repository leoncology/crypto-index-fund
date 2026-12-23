// Number formatting, a copy of dashboard/fmt.py: true minus sign, exact-tie rounding to the even
// digit (as Python does) and a dash for a missing value.

const MINUS = '−' // the true minus sign, not a hyphen
const DASH = '—' // em dash for "no value"

type Num = number | null | undefined

// true when there is no value to show
const bad = (x: Num): x is null | undefined => x == null || Number.isNaN(x)

// Puts a comma before every group of three digits, counting from the right
const commas = (digits: string) => digits.replace(/\B(?=(\d{3})+$)/g, ',')

// A non-negative number with exactly dp decimals, rounded like Python: a true tie goes to the even
// digit. (toFixed alone rounds a tie upwards.)
function fixed(a: number, dp: number): string {
  if (!Number.isFinite(a)) return 'inf'
  // 100 decimals spells out the number exactly as the computer stores it
  const [whole, frac] = a.toFixed(100).split('.')
  let n = BigInt(whole + frac.slice(0, dp)) // the digits we keep, as one integer
  const rest = frac.slice(dp) // the digits we drop
  const half = '5' + '0'.repeat(rest.length - 1) // what an exact half looks like
  // Round up when above a half, or exactly a half and the last kept digit is odd
  if (rest > half || (rest === half && n % 2n === 1n)) n += 1n
  const text = n.toString().padStart(dp + 1, '0') // keep a leading "0." for numbers under 1
  return dp ? `${text.slice(0, -dp)}.${text.slice(-dp)}` : text
}

// fixed() with thousands commas in the whole-number part
function grouped(a: number, dp: number): string {
  const [whole, frac] = fixed(a, dp).split('.')
  return frac === undefined ? commas(whole) : `${commas(whole)}.${frac}`
}

// The plain hyphen Python puts in front of negative numbers (including -0)
const hyphen = (x: number) => (x < 0 || Object.is(x, -0) ? '-' : '')

/** $1,174.68 ; −$3.00 ; — when missing. */
export function money(x: number | null, dp = 2): string {
  if (bad(x)) return DASH
  return `${x < 0 ? MINUS : ''}$${grouped(Math.abs(x), dp)}`
}

/** +$19.10 / −$4.02 (planned trades). Zero shows as +$0.00. */
export function signedMoney(x: number | null, dp = 2): string {
  if (bad(x)) return DASH
  return `${x < 0 ? MINUS : '+'}$${grouped(Math.abs(x), dp)}`
}

/** x is a fraction (0.25 = 25%). signed adds + for gains. */
export function pct(x: number | null, dp = 1, signed = false): string {
  if (bad(x)) return DASH
  const v = x * 100
  const shown = Math.abs(v)
  // a loss so small that it rounds to zero gets no minus sign
  const sign = v < 0 && Number(fixed(shown, dp)) > 0 ? MINUS : signed ? '+' : ''
  return `${sign}${grouped(shown, dp)}%`
}

/** x is already in percentage points: +2.3 pp / −0.5 pp / +0.0 pp. */
export function pp(x: number | null, dp = 1): string {
  if (bad(x)) return DASH
  const sign = x < 0 && Number(fixed(Math.abs(x), dp)) > 0 ? MINUS : '+'
  return `${sign}${grouped(Math.abs(x), dp)} pp`
}

/** Coin quantity: big numbers with commas, small ones with enough digits to be readable. */
export function units(x: number | null): string {
  if (bad(x)) return DASH
  const a = Math.abs(x)
  if (a >= 1000) return hyphen(x) + grouped(a, 0)
  if (a >= 1) return hyphen(x) + grouped(a, 3)
  if (a === 0) return '0.00'
  if (a >= 1e-4) {
    // 4 significant digits, trailing zeros removed (Python's ".4g")
    const exponent = Number(a.toExponential().split('e')[1]) // e.g. -2 for 0.0316
    return hyphen(x) + fixed(a, 3 - exponent).replace(/\.?0+$/, '')
  }
  // very small: scientific notation with at least two exponent digits, as Python writes it
  return x.toExponential(3).replace(/e([+-])(\d)$/, 'e$10$2')
}

/** Fill price: $209.40 ; $0.2421 ; $0.00000894 (4 significant digits under $1). */
export function price(x: number | null): string {
  if (bad(x)) return DASH
  if (Math.abs(x) >= 1) return `$${hyphen(x)}${grouped(Math.abs(x), 2)}`
  // decimals needed to keep 4 significant digits
  const digits = x ? Math.max(4, -Math.floor(Math.log10(Math.abs(x))) + 3) : 2
  return `$${hyphen(x)}${fixed(Math.abs(x), digits).replace(/0+$/, '')}` // drop trailing zeros
}

/** A whole number with commas: 12,345. */
export function count(n: number | null): string {
  if (bad(n)) return DASH
  const whole = Math.trunc(n) // Python's int() cuts the decimals off
  return (whole < 0 ? '-' : '') + commas(String(Math.abs(whole)))
}
