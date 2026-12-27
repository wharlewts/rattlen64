//! Direct service arithmetic vectors. I_synthetic, no CPU steps, no ROM,
//! no input. Each request is evaluated for both directions.
#![dialect(Rust)]
#![targets("x86_64-linux")]

fn clocks(to_ram: bool, length: u32, address: u32) -> u32 {
    MODEL_CALL
}

#[unconfined]
fn main() {
    for beats in 1u32..513 {
        for row_index in 0u32..6 {
            let rows = match row_index {
                0 => 1u32, 1 => 2u32, 2 => 3u32, 3 => 8u32, 4 => 255u32, _ => 256u32,
            };
            for stride_index in 0u32..3 {
                let skip = match stride_index { 0 => 0u32, 1 => 8u32, _ => 4088u32 };
                let request = (skip << 20) | (rows.wrapping_sub(1) << 12)
                    | beats.wrapping_sub(1).wrapping_mul(8);
                for column in 0u32..4 {
                    let address = match column {
                        0 => 0u32, 1 => 0x7F8u32, 2 => 0x400u32, _ => 0xFFFF_FFFFu32,
                    };
                    let length = if column == 3 { request | 0x0070_0007 } else { request };
                    println!("{},{},{},{}", length, address, clocks(false, length, address),
                        clocks(true, length, address));
                }
            }
        }
    }
}
