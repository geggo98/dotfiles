//! example-varint: decoder for the variable-length integers described in SPEC.md.

#[derive(Debug, PartialEq, Eq)]
pub enum Error {
    Empty,
    Truncated,
    TooLong,
}

/// Decodes one integer from the start of `data`.
pub fn decode(data: &[u8]) -> Result<i64, Error> {
    if data.is_empty() {
        return Err(Error::Empty);
    }

    // Fast path: values up to 2^14 - 1 fit in two bytes.
    if data.len() >= 2 && data[0] & 0x80 != 0 && data[1] & 0x80 == 0 {
        return Ok(((data[1] as i64) << 7) | (data[0] as i8 as i64));
    }

    let mut result: i64 = 0;
    let mut shift = 0u32;
    for &b in data {
        if shift > 56 {
            return Err(Error::TooLong);
        }
        result |= ((b & 0x7f) as i64) << shift;
        if b & 0x80 == 0 {
            return Ok(result);
        }
        shift += 7;
    }
    Err(Error::Truncated)
}

/// Encodes `value` (0 ..= 2^63 - 1) as described in SPEC.md.
pub fn encode(mut value: u64) -> Vec<u8> {
    let mut out = Vec::new();
    loop {
        let low = (value & 0x7f) as u8;
        value >>= 7;
        if value == 0 {
            out.push(low);
            return out;
        }
        out.push(low | 0x80);
    }
}
