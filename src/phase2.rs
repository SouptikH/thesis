use ark_poly::univariate::DensePolynomial;
use ark_poly_commit::kzg10::{Commitment, KZG10, Powers, Randomness};
use ark_bn254::{Bn254, Fr};

type KZG = KZG10<Bn254, DensePolynomial<Fr>>;

pub fn phase2_commit(
    powers: &Powers<Bn254>,
    poly: &DensePolynomial<Fr>,
) -> (Commitment<Bn254>, Randomness<Fr, DensePolynomial<Fr>>) {
    KZG::commit(powers, poly, None, None).expect("commit failed")
}