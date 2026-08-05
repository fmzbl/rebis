//! Quantity: what a value is in the numeric plane.
//!
//! **Integers and rationals, never floats.** A language whose whole pitch is
//! that a run can be audited should not put `0.30000000000000004` in a trace
//! and ask a reader to accept it. A third is a third here, and it stays one
//! however many times it is added to itself.
//!
//! Everything is kept normalized — reduced by the greatest common divisor, sign
//! carried by the numerator — so equality is structural and two quantities that
//! are the same number are the same value. That matters more than it sounds:
//! the trichotomy gate branches on sign, and a denominator that could be
//! negative would make the sign of a value depend on how it was written.
//!
//! Overflow is an error rather than a wrap. A budget that silently became
//! negative would be worse than a run that stopped and said so.

use std::cmp::Ordering;
use std::fmt;

/// A rational quantity, always normalized: `gcd(|num|, den) == 1`, `den > 0`.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Number {
    num: i128,
    den: i128,
}

/// What went wrong, in words a program's diagnostic can carry.
pub type NumberError = String;

fn gcd(mut a: i128, mut b: i128) -> i128 {
    while b != 0 {
        let t = b;
        b = a % b;
        a = t;
    }
    a.abs()
}

/// Is `a/b` a closer approximation to `n/d` than `c/e` is?
///
/// Both candidates come from the same continued fraction, so their errors are
/// small; the products below stay well inside range for anything that got here.
/// If one somehow does not, the caller keeps the convergent, which is never a
/// bad answer.
fn nearer(
    target_num: i128,
    target_den: i128,
    one_num: i128,
    one_den: i128,
    two_num: i128,
    two_den: i128,
) -> bool {
    let gap = |num: i128, den: i128| {
        target_num.checked_mul(den).and_then(|left| {
            num.checked_mul(target_den)
                .map(|right| (left - right).abs())
        })
    };
    match (gap(one_num, one_den), gap(two_num, two_den)) {
        (Some(one), Some(two)) => match (one.checked_mul(two_den), two.checked_mul(one_den)) {
            (Some(left), Some(right)) => left < right,
            _ => false,
        },
        _ => false,
    }
}

impl Number {
    /// Zero — and the identity of the monoid `$` folds with, so the empty fold
    /// answers this.
    pub const ZERO: Number = Number { num: 0, den: 1 };
    /// One.
    pub const ONE: Number = Number { num: 1, den: 1 };

    /// A whole number.
    #[must_use]
    pub const fn integer(value: i128) -> Number {
        Number { num: value, den: 1 }
    }

    /// A ratio, reduced. `den` of zero is refused rather than saturated: a
    /// program that divided by nothing asked a question with no answer, and
    /// answering it anyway is how a wrong number reaches a report.
    /// # Errors
    ///
    /// When `den` is zero.
    pub fn ratio(num: i128, den: i128) -> Result<Number, NumberError> {
        if den == 0 {
            return Err("division by zero".to_string());
        }
        let sign = if den < 0 { -1 } else { 1 };
        let divisor = gcd(num, den).max(1);
        Ok(Number {
            num: sign * (num / divisor),
            den: (den / divisor).abs(),
        })
    }

    /// Whether this is a whole number.
    #[must_use]
    pub const fn is_integer(&self) -> bool {
        self.den == 1
    }

    /// The whole part, truncated toward zero. Used where a count is wanted and
    /// a ratio is what arrived.
    #[must_use]
    pub const fn truncated(&self) -> i128 {
        self.num / self.den
    }

    /// Read a quantity the way a program writes one: `42`, `-7`, `3/4`.
    ///
    /// This is also the rule that lets the planes compose — a numeral that
    /// crossed out into the text plane and back in reads as itself, so a value
    /// bound by `=` in one plane is usable as a quantity in the other.
    /// # Errors
    ///
    /// When the text does not read as a whole number or a ratio.
    pub fn parse(text: &str) -> Result<Number, NumberError> {
        let text = text.trim();
        if text.is_empty() {
            return Err("empty quantity".to_string());
        }
        let (num, den) = match text.split_once('/') {
            Some((n, d)) => (n.trim(), d.trim()),
            None => (text, "1"),
        };
        let num: i128 = num
            .parse()
            .map_err(|_| format!("{text:?} is not a quantity"))?;
        let den: i128 = den
            .parse()
            .map_err(|_| format!("{text:?} is not a quantity"))?;
        Number::ratio(num, den)
    }

    /// Whether a bare word is written as a quantity.
    ///
    /// Used by the plane to tell a numeral from a name: inside `| |` a token
    /// that reads as a number IS one, and anything else is a name to look up.
    #[must_use]
    pub fn looks_numeric(text: &str) -> bool {
        Number::parse(text).is_ok()
    }

    /// `a + b` — the monoid operation of this plane.
    ///
    /// Not `std::ops::Add`: addition here can fail, and a trait that must
    /// return a `Number` would have to saturate or panic to say so.
    /// # Errors
    ///
    /// When the result would overflow.
    #[allow(clippy::should_implement_trait)]
    pub fn add(self, other: Number) -> Result<Number, NumberError> {
        let num = self
            .num
            .checked_mul(other.den)
            .and_then(|left| {
                other
                    .num
                    .checked_mul(self.den)
                    .and_then(|r| left.checked_add(r))
            })
            .ok_or_else(|| "quantity overflowed".to_string())?;
        let den = self
            .den
            .checked_mul(other.den)
            .ok_or_else(|| "quantity overflowed".to_string())?;
        Number::ratio(num, den)
    }

    /// `a * b`.
    /// # Errors
    ///
    /// When the result would overflow.
    pub fn multiply(self, other: Number) -> Result<Number, NumberError> {
        let num = self
            .num
            .checked_mul(other.num)
            .ok_or_else(|| "quantity overflowed".to_string())?;
        let den = self
            .den
            .checked_mul(other.den)
            .ok_or_else(|| "quantity overflowed".to_string())?;
        Number::ratio(num, den)
    }

    /// `-a` — the involution. Applying it twice is exactly the original, which
    /// is the same law `^` obeys in the text plane.
    #[must_use]
    pub const fn negated(self) -> Number {
        Number {
            num: -self.num,
            den: self.den,
        }
    }

    /// `1/a`. Refused for zero, which has no reciprocal.
    /// # Errors
    ///
    /// When the quantity is zero.
    pub fn reciprocal(self) -> Result<Number, NumberError> {
        if self.num == 0 {
            return Err("zero has no reciprocal".to_string());
        }
        Number::ratio(self.den, self.num)
    }

    /// `a mod n`, with the sign of `n` — the regime `/` establishes.
    ///
    /// Defined for whole numbers only. A remainder of a third has no reading
    /// anyone agrees on, and inventing one here would make a digital root
    /// depend on how a quantity happened to be written.
    /// # Errors
    ///
    /// When either side is not whole, or the regime is zero.
    pub fn modulo(self, regime: Number) -> Result<Number, NumberError> {
        if !self.is_integer() || !regime.is_integer() {
            return Err("a regime applies to whole numbers".to_string());
        }
        if regime.num == 0 {
            return Err("a regime of zero divides by nothing".to_string());
        }
        let rest = self.num.rem_euclid(regime.num.abs());
        Ok(Number::integer(if regime.num < 0 && rest != 0 {
            rest - regime.num.abs()
        } else {
            rest
        }))
    }

    /// The nearest quantity whose denominator is at most `limit`.
    ///
    /// Exactness has a cost that only shows up in iteration: Newton's method on
    /// nine returns `76293945313/25431315104` rather than `3`, and every round
    /// multiplies the denominator again. Without a way to step back onto a
    /// coarser grid, any iterative method here grows until it stops being
    /// readable — which is the same complaint about floats, arriving from the
    /// other direction.
    ///
    /// Truncates the continued-fraction expansion, which gives the *best*
    /// rational approximation for the size of denominator allowed rather than
    /// merely a close one.
    ///
    /// # Errors
    ///
    /// When `limit` is not a whole number of at least one.
    pub fn nearest(self, limit: Number) -> Result<Number, NumberError> {
        if !limit.is_integer() || limit.num < 1 {
            return Err("a bound on a denominator is a whole number of at least one".to_string());
        }
        let bound = limit.num;
        if self.den <= bound {
            return Ok(self);
        }
        // Convergents of the continued fraction, which are exactly the best
        // approximations there are. Walk them until the denominator would
        // exceed the bound, then take the best step *toward* the one that
        // overshot — the semiconvergent — and keep whichever of the two lands
        // nearer.
        let (whole, part) = (self.num.abs(), self.den);
        let (mut n, mut d) = (whole, part);
        let (mut near_num, mut near_den) = (1i128, 0i128);
        let (mut far_num, mut far_den) = (0i128, 1i128);
        while d != 0 {
            let step = n / d;
            let num = step * near_num + far_num;
            let den = step * near_den + far_den;
            if den > bound {
                // How far along this step we can go and still fit.
                let room = (bound - far_den) / near_den;
                let (part_num, part_den) = (room * near_num + far_num, room * near_den + far_den);
                if nearer(whole, part, part_num, part_den, near_num, near_den) {
                    (near_num, near_den) = (part_num, part_den);
                }
                break;
            }
            (far_num, far_den) = (near_num, near_den);
            (near_num, near_den) = (num, den);
            (n, d) = (d, n % d);
        }
        let approximation = Number::ratio(near_num, near_den.max(1))?;
        Ok(if self.num < 0 {
            approximation.negated()
        } else {
            approximation
        })
    }

    /// Magnitude — the quantity without its sign.
    #[must_use]
    pub const fn magnitude(self) -> Number {
        Number {
            num: self.num.abs(),
            den: self.den,
        }
    }

    /// Negative, zero, or positive — what the trichotomy gate branches on.
    #[must_use]
    pub fn sign(self) -> Ordering {
        self.num.cmp(&0)
    }
}

impl PartialOrd for Number {
    fn partial_cmp(&self, other: &Number) -> Option<Ordering> {
        Some(self.cmp(other))
    }
}

impl Ord for Number {
    fn cmp(&self, other: &Number) -> Ordering {
        compare(self.num, self.den, other.num, other.den)
    }
}

/// Compare `a/b` against `c/d` exactly, without ever multiplying them.
///
/// Cross-multiplication is the obvious way and it overflows for values that
/// are themselves perfectly representable — two quantities near the limit
/// compare equal because their products saturate, which is a wrong answer
/// rather than a refused one.
///
/// This walks the continued-fraction expansion instead: compare whole parts,
/// and if they agree, compare the remainders — which means comparing their
/// reciprocals, so the order flips each round. Euclid guarantees it stops.
fn compare(mut a: i128, mut b: i128, mut c: i128, mut d: i128) -> Ordering {
    let mut flipped = false;
    loop {
        let (whole_left, whole_right) = (a.div_euclid(b), c.div_euclid(d));
        if whole_left != whole_right {
            let ordering = whole_left.cmp(&whole_right);
            return if flipped {
                ordering.reverse()
            } else {
                ordering
            };
        }
        let (rest_left, rest_right) = (a.rem_euclid(b), c.rem_euclid(d));
        match (rest_left == 0, rest_right == 0) {
            (true, true) => return Ordering::Equal,
            (true, false) => {
                return if flipped {
                    Ordering::Greater
                } else {
                    Ordering::Less
                }
            }
            (false, true) => {
                return if flipped {
                    Ordering::Less
                } else {
                    Ordering::Greater
                }
            }
            (false, false) => {}
        }
        // Comparing the remainders means comparing their reciprocals, which
        // reverses the order — hence the flag rather than a second branch.
        (a, b, c, d) = (b, rest_left, d, rest_right);
        flipped = !flipped;
    }
}

impl fmt::Display for Number {
    /// The decimal form a quantity takes when it crosses into the text plane.
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        if self.den == 1 {
            write!(formatter, "{}", self.num)
        } else {
            write!(formatter, "{}/{}", self.num, self.den)
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_third_added_three_times_is_exactly_one() {
        // The reason there are no floats. In binary this is 0.9999999999999999.
        let third = Number::ratio(1, 3).unwrap();
        let sum = third.add(third).unwrap().add(third).unwrap();
        assert_eq!(sum, Number::ONE);
        assert_eq!(sum.to_string(), "1");
    }

    #[test]
    fn quantities_are_normalized_so_equality_is_structural() {
        assert_eq!(Number::ratio(2, 4).unwrap(), Number::ratio(1, 2).unwrap());
        assert_eq!(Number::ratio(1, -2).unwrap().to_string(), "-1/2");
        assert_eq!(Number::ratio(-4, -8).unwrap().to_string(), "1/2");
    }

    #[test]
    fn negation_is_an_involution() {
        // The same law `^` obeys in the text plane.
        for n in [
            Number::integer(7),
            Number::ratio(-3, 5).unwrap(),
            Number::ZERO,
        ] {
            assert_eq!(n.negated().negated(), n);
        }
    }

    #[test]
    fn a_numeral_crossing_out_and_back_reads_as_itself() {
        // What lets the two planes compose: a value bound in one is usable in
        // the other.
        for n in [
            Number::integer(42),
            Number::integer(-7),
            Number::ratio(3, 4).unwrap(),
        ] {
            assert_eq!(Number::parse(&n.to_string()).unwrap(), n);
        }
    }

    #[test]
    fn dividing_by_nothing_is_refused_rather_than_saturated() {
        assert!(Number::ratio(1, 0).is_err());
        assert!(Number::ZERO.reciprocal().is_err());
    }

    #[test]
    fn a_regime_reduces_the_way_a_digital_root_needs() {
        let nine = Number::integer(9);
        assert_eq!(
            Number::integer(38).modulo(nine).unwrap(),
            Number::integer(2)
        );
        // Negative values still land inside the regime, which is what makes
        // reduction total rather than conditional on sign.
        assert_eq!(
            Number::integer(-1).modulo(nine).unwrap(),
            Number::integer(8)
        );
        // And a ratio has no agreed remainder, so it is refused.
        assert!(Number::ratio(1, 2).unwrap().modulo(nine).is_err());
    }

    #[test]
    fn overflow_stops_the_run_rather_than_wrapping() {
        let huge = Number::integer(i128::MAX);
        assert!(huge.add(huge).is_err());
        assert!(huge.multiply(huge).is_err());
    }

    #[test]
    fn ordering_survives_values_whose_product_would_not() {
        let big = Number::ratio(i128::MAX, 7).unwrap();
        let bigger = Number::ratio(i128::MAX, 3).unwrap();
        assert!(big < bigger);
        assert_eq!(big.cmp(&big), Ordering::Equal);
    }

    /// The reason `nearest` exists: Newton's method on nine converges to a
    /// value that IS three to eleven figures and is unreadable as one.
    #[test]
    fn an_iteration_that_blew_up_can_be_stepped_back_onto_a_coarse_grid() {
        let converged = Number::ratio(76_293_945_313, 25_431_315_104).unwrap();
        assert_eq!(
            converged.nearest(Number::integer(100)).unwrap(),
            Number::integer(3)
        );
        assert_eq!(
            converged.nearest(Number::integer(1)).unwrap(),
            Number::integer(3)
        );
    }

    #[test]
    fn a_coarser_grid_gives_the_best_approximation_on_it_not_merely_a_close_one() {
        // 22/7 is the best approximation to pi with a denominator under 15, and
        // 355/113 the best under 16604 — the classic pair. A truncation that
        // ignored semiconvergents would miss 311/99.
        let pi = Number::ratio(314_159_265_359, 100_000_000_000).unwrap();
        assert_eq!(
            pi.nearest(Number::integer(10)).unwrap(),
            Number::ratio(22, 7).unwrap()
        );
        assert_eq!(
            pi.nearest(Number::integer(99)).unwrap(),
            Number::ratio(311, 99).unwrap()
        );
        assert_eq!(
            pi.nearest(Number::integer(200)).unwrap(),
            Number::ratio(355, 113).unwrap()
        );
    }

    #[test]
    fn rounding_keeps_the_sign_and_leaves_what_already_fits_alone() {
        let third = Number::ratio(-1, 3).unwrap();
        assert_eq!(third.nearest(Number::integer(3)).unwrap(), third);
        assert_eq!(third.nearest(Number::integer(1)).unwrap(), Number::ZERO);
        assert_eq!(
            Number::ratio(-76_293_945_313, 25_431_315_104)
                .unwrap()
                .nearest(Number::integer(100))
                .unwrap(),
            Number::integer(-3)
        );
        assert!(Number::ONE.nearest(Number::ZERO).is_err());
        assert!(Number::ONE.nearest(Number::ratio(1, 2).unwrap()).is_err());
    }

    #[test]
    fn magnitude_drops_the_sign_and_nothing_else() {
        let value = Number::ratio(-3, 4).unwrap();
        assert_eq!(value.magnitude(), Number::ratio(3, 4).unwrap());
        assert_eq!(value.magnitude().magnitude(), value.magnitude());
        assert_eq!(Number::ZERO.magnitude(), Number::ZERO);
    }

    #[test]
    fn what_reads_as_a_quantity_and_what_does_not() {
        assert!(Number::looks_numeric("42"));
        assert!(Number::looks_numeric("-7"));
        assert!(Number::looks_numeric("3/4"));
        assert!(!Number::looks_numeric("calls"));
        assert!(!Number::looks_numeric("std-twice"));
        assert!(!Number::looks_numeric(""));
    }
}
