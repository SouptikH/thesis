#![allow(dead_code)]

use ark_bn254::Fr;
use ark_ff::Field;

const SCALE_BITS: u32 = 16;
const SCALE: u64 = 1u64 << SCALE_BITS;

pub fn encode(x: f64) -> Fr {
    let scaled = (x * SCALE as f64).round() as i64;
    if scaled >= 0 {
        Fr::from(scaled as u64)
    } else {
        -Fr::from((-scaled) as u64)
    }
}

pub fn encode_epsilon(eps: f64) -> Fr {
    let scaled = (eps * (SCALE as f64).powi(2)).round() as i64;
    Fr::from(scaled as u64)
}

pub fn horner_eval_rescaled(coeffs: &[Fr], x_tilde: Fr) -> Fr {
    let s_inv = Fr::from(SCALE).inverse().unwrap();
    let mut result = *coeffs.last().unwrap();
    for c in coeffs.iter().rev().skip(1) {
        result = result * x_tilde * s_inv + c;
    }
    result
}
