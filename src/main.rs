mod phase1;
mod phase2;
mod phase3;
mod phase4;

use ark_bn254::{Bn254, Fr};
use ark_poly::univariate::DensePolynomial;
use ark_poly::{DenseUVPolynomial, Polynomial};
use ark_poly_commit::kzg10::{KZG10, Powers};
use ark_std::test_rng;
use serde::Deserialize;
use std::borrow::Cow;
use std::fs;
use std::path::Path;

#[derive(Deserialize)]
struct PolyInput {
    coeffs: Vec<f64>,
    eval_point: f64,
    extra_points: Vec<f64>,
}

fn f64_to_fr(x: f64) -> Fr {
    let r = x.round() as i64;
    if r >= 0 {
        Fr::from(r as u64)
    } else {
        -Fr::from((-r) as u64)
    }
}

fn main() {
    println!("--- Phase 1 + 2 + 3 + 4 (KZG over BN254) ---");

    let path = Path::new("poly_input.json");
    let input: PolyInput = if path.exists() {
        let raw = fs::read_to_string(path).expect("failed reading poly_input.json");
        serde_json::from_str(&raw).expect("failed parsing poly_input.json")
    } else {
        println!("(no poly_input.json — falling back to default 3 + 2x + x^2)");
        PolyInput {
            coeffs: vec![3.0, 2.0, 1.0],
            eval_point: 5.0,
            extra_points: vec![2.0, 5.0, 7.0],
        }
    };

    if input.coeffs.is_empty() {
        panic!("coeffs cannot be empty");
    }

    let coeffs_fr: Vec<Fr> = input.coeffs.iter().copied().map(f64_to_fr).collect();
    let degree = coeffs_fr.len() - 1;
    let poly = DensePolynomial::from_coefficients_vec(coeffs_fr);
    println!("Polynomial degree = {}.", degree);

    let mut rng = test_rng();
    let params = KZG10::<Bn254, DensePolynomial<Fr>>::setup(degree.max(1), false, &mut rng)
        .expect("setup failed");

    let gamma_vec: Vec<_> = params
        .powers_of_gamma_g
        .iter()
        .map(|(_, v)| *v)
        .collect();

    let powers = Powers {
        powers_of_g: Cow::Owned(params.powers_of_g[..=degree].to_vec()),
        powers_of_gamma_g: Cow::Owned(gamma_vec),
    };
    println!("Phase 1: KZG powers built.");

    let (commitment, _rand) = phase2::phase2_commit(&powers, &poly);
    println!("Phase 2: commitment = {:?}", commitment);

    let x = f64_to_fr(input.eval_point);
    let value = poly.evaluate(&x);
    let computed = phase3::phase3_evaluate(&poly, x);
    assert_eq!(value, computed);
    println!(
        "Phase 3: P({}) evaluated. Field element matches direct evaluate.",
        input.eval_point
    );

    let pts: Vec<Fr> = input.extra_points.iter().copied().map(f64_to_fr).collect();
    let vals: Vec<Fr> = pts.iter().map(|p| poly.evaluate(p)).collect();
    let ok = phase4::phase4_verify(&poly, &pts, &vals);
    println!("Phase 4 batch verify: {}", ok);

    println!("--- KZG phases done ---");
}
