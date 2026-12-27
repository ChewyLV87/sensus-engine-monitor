// Offline replay: no live data, raw timestamps or personal identifiers.
pub const LABEL: &str = "TEST RECORDING";
pub const FRAMES: &[[Option<f32>; 11]] = &[
    [Some(0.050000), Some(22.117680), Some(105.000000), Some(62.000000), Some(54.000000), None, None, Some(6.666667), None, None, None],
    [Some(0.650000), Some(44.825165), Some(168.000000), Some(74.000000), Some(66.000000), None, None, Some(7.800000), None, None, None],
    [Some(1.220000), Some(90.829940), Some(294.000000), Some(86.000000), Some(76.000000), None, None, Some(7.428571), None, None, None],
    [Some(0.300000), Some(31.849459), Some(126.000000), Some(92.000000), None, None, None, Some(5.142857), None, None, None],
];
