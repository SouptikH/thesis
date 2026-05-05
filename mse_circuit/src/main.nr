fn main(
    y_tilde: pub [Field; 100],
    v:       pub [Field; 100],
    epsilon_tilde: pub Field,
    n: pub Field,
) {
    let mut S: Field = 0;

    for i in 0..100 {
        let e_i = v[i] - y_tilde[i];
        let s_i = e_i * e_i;
        S = S + s_i;
    }

    let bound = n * epsilon_tilde;
    let diff = bound - S;

    range_check_64(diff);
}

fn range_check_64(value: Field) {
    // N must be a compile-time constant in the generic slot, not a runtime argument
    let bits: [u1; 64] = value.to_le_bits();

    let mut reconstructed: Field = 0;
    let mut power: Field = 1;

    for i in 0..64 {
        // cast u1 to Field explicitly
        let bit: Field = bits[i] as Field;
        reconstructed = reconstructed + bit * power;
        power = power * 2;
    }

    assert(reconstructed == value);
}