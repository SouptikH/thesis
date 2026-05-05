use ark_poly::univariate::DensePolynomial;
use ark_poly::Polynomial;
use ark_bn254::Fr;

// Phase 3 = evaluation 
pub fn phase3_evaluate(
    poly: &DensePolynomial<Fr>,
    point: Fr,
) -> Fr {
    poly.evaluate(&point)
}
