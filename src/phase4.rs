use ark_poly::univariate::DensePolynomial;
use ark_poly::Polynomial;
use ark_bn254::Fr;

pub fn phase4_verify(
    poly: &DensePolynomial<Fr>,
    points: &[Fr],
    values: &[Fr],
) -> bool {
    assert_eq!(points.len(), values.len());

    for (x, expected) in points.iter().zip(values.iter()) {
        let computed = poly.evaluate(x);

        if &computed != expected {
            println!("❌ Mismatch at point {:?}: expected {:?}, got {:?}", x, expected, computed);
            return false;
        }
    }

    println!("PASSED : All evaluations match!");
    true
}